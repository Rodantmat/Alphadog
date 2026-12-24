#!/usr/bin/env python3
"""X2 R6TEST: tests T2,T3,T4,T7,T10,T12,T13,T14 from X2_ONLINE_R6. Research only.
Reads existing tables/modules unchanged; writes ONLY nba_research.x2_r6test_out. env: R6=dev|final  ONLY=T2,T3 (optional)
Windows: dev <= 2026-01-31 | val 2026-02-01..06-30 | final >= 2026-07-01. R6=dev loads nothing after 2026-06-30.
Grades = official settlement (x2_settle_legs). VARIANTS below were fixed before any run; nothing is tuned from results."""
import os, sys, json, time, signal, traceback
R6 = os.environ.get("R6", "dev")
os.environ["STAGE"] = "final" if R6 == "final" else "val"      # research_x2_under reads this at import: how far it loads
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
from scipy.special import expit
from scipy import stats as st
import research_x2_under as U
import research_x2_pricing as PR
V = U.V
T0 = time.time(); OUT = []; RNG = np.random.default_rng(20261224); PV = []
END = "2026-12-31" if R6 == "final" else "2026-06-30"

VARIANTS = {
    "T4A_blk_U": "Under; blocks (book coverage fell after 2026-10-16); all apps pooled; one per player; rank p/BE-1; top 10 a day",
    "T4B_lowmin_U": "Under; any prop; expected minutes < 12; same ranking; top 10 a day",
    "T7A_arena_U": "Under; ast, blk, stl, reb; baseline mean x total-stat arena factor (prior games, shrink n/(n+41)); rank p/BE-1; top 10",
    "T7B_arena_O": "Over mirror of T7A",
    "T12A_ref_U": "Under; pts, pra, pr, pa, fantasy (crew points factor), fta, ftm (crew FTA factor), pf (crew PF factor); top 10",
    "T12B_ref_O": "Over mirror of T12A",
    "T13A_star_U": "Under; stars only (prior 10-game usage >= .27 and minutes >= 30); top 10",
    "T13B_role_U": "Under; role players only (prior 10-game minutes < 28); top 10",
    "T14A_b2b_U": "Under; player on zero rest days (days since last game - 1 = 0); top 10",
    "T14B_last3w_U": "Under; last three weeks of the regular season only; top 10 (no 2026-27 data)",
    "T14C_playoffs_U": "Under; playoffs and play-in only; top 10 (no 2026-27 data)",
    "T3B_bestline_U": "Under; app main line >= 0.5 above EVERY other app's main line (captures within 30 min); pooled; top 10",
    "T3C_bestline_O": "Over; app main line >= 0.5 below every other app's line; pooled; top 10",
    "T10A_move": "take at the window line the side a ridge logistic (fit on dev window->close moves) predicts with |p-.5| >= .15; top 10 per app",
}
PLAIN_NOTE = "plain control = same pool, same N, ranked by the unchanged baseline; random control = same count per app-day-side from the pool"

def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return None if (v != v or v in (np.inf, -np.inf)) else round(v, 4)
    return v
def emit(sec, **r):
    OUT.append((R6, sec, len(OUT), json.dumps({k: clean(v) for k, v in r.items()}, default=str)))
def save():
    with V.C.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_r6test_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_r6test_out WHERE stage=%s", (R6,))
        with cur.copy("COPY nba_research.x2_r6test_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
def window(d): return np.where(d <= "2026-01-31", "dev", np.where(d <= "2026-06-30", "val", "final"))
def idnum(s): return pd.to_numeric(s.astype(str).str.replace(r"[^0-9.]", "", regex=True), errors="coerce").astype(float)  # "nba_1", "0022..", "1.0"
def truthy(s): return s.astype(str).isin(["t", "True", "true", "1"])
WINS = ["dev", "val", "final"] if R6 == "final" else ["dev", "val"]

# ------------------------------------------------------------------ statistics
def graded(T): return T[T.y.notna()]
def boot_days(t, n=2000):
    s = t["sum"].values.astype(float); c = t["size"].values.astype(float)
    ix = RNG.integers(0, len(s), (n, len(s))); return s[ix].sum(1) / c[ix].sum(1)
def daysum(T):
    g = graded(T); return (g.y / g.be - 1).groupby(g.d).agg(["sum", "size"])
def pval(T):
    g = graded(T)
    if len(g) < 10 or g.d.nunique() < 8: return np.nan
    r = (g.y / g.be - 1).values; m = r.mean()
    s = pd.Series(r - m).groupby(g.d.values).sum(); k = len(s)
    se = np.sqrt((s ** 2).sum() * k / (k - 1)) / len(r)
    return float(st.t.sf(m / se, k - 1)) if se > 0 else np.nan
def stat(T, ci=True):
    g = graded(T)
    if not len(g): return dict(n=int(len(T)), graded=0)
    d = dict(n=int(len(T)), graded=int(len(g)), days=int(g.d.nunique()), hit=float(g.y.mean()), be=float(g.be.mean()), roi=float((g.y / g.be - 1).mean()))
    if ci and g.d.nunique() > 5:
        x = boot_days(daysum(g)); d["lo95"], d["hi95"] = float(np.quantile(x, .025)), float(np.quantile(x, .975))
    return d
def paired(T, B, n=2000):
    """ROI(T) - ROI(B), resampling the union of days."""
    a, b = daysum(T), daysum(B)
    x = a.join(b, how="outer", lsuffix="_a", rsuffix="_b").fillna(0)
    if len(x) < 6 or not a["size"].sum() or not b["size"].sum(): return {}
    ix = RNG.integers(0, len(x), (n, len(x)))
    v = x.sum_a.values[ix].sum(1) / np.maximum(x.size_a.values[ix].sum(1), 1) - x.sum_b.values[ix].sum(1) / np.maximum(x.size_b.values[ix].sum(1), 1)
    return dict(diff=float(a["sum"].sum() / a["size"].sum() - b["sum"].sum() / b["size"].sum()), lo95=float(np.quantile(v, .025)), hi95=float(np.quantile(v, .975)))
def draws(S, T):
    """same number of legs per app-day-side drawn at random from the pool: exact expectation and sampling sd (no simulation)."""
    key = ["app", "d", "side"]
    S = S[S.y.notna()].drop_duplicates(["d", "nk", "bp", "line", "side", "app"]); t = T[T.y.notna()]
    if not len(t) or not len(S): return {}
    g = (S.y / S.be - 1).groupby([S[k] for k in key]).agg(["mean", "var", "size"])
    k = t.groupby(key).size().rename("k"); x = g.join(k, how="inner")
    if not len(x): return {}
    kk = np.minimum(x.k, x["size"]); n = kk.sum(); exp = float((kk * x["mean"]).sum() / n)
    var = float((kk * x["var"].fillna(0) * (x["size"] - kk) / np.maximum(x["size"] - 1, 1)).sum() / n ** 2)
    obs = float((t.y / t.be - 1).mean()); sd = var ** .5
    return dict(obs=obs, random=exp, random_p95=exp + 1.645 * sd, p=float(st.norm.sf((obs - exp) / sd)) if sd > 0 else None)
def pick(S, key, N):
    S = S[S[key].notna()].sort_values(["d", key, "nk", "app", "bp", "line"], ascending=[True, False, True, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    return S[S.groupby("d").cumcount() < N]
def per_app_pick(S, key, N):
    S = S[S[key].notna()].sort_values(["d", "app", key, "nk", "bp", "line"], ascending=[True, True, False, True, True, True], kind="stable").drop_duplicates(["d", "app", "nk"])
    return S[S.groupby(["d", "app"]).cumcount() < N]
def half_mask(T): return np.abs(T.line.values - np.round(T.line.values)) > 1e-6

def report(name, T, plain=None, pool=None):
    """one confirmatory variant over all loaded windows."""
    for w in WINS:
        t = T[T.win == w]
        p = pval(t)
        emit("variant", rule=name, window=w, p_roi=p, **stat(t))
        if t.y.notna().sum() < 1: continue
        PV.append((name, w, p))
        for nm, h in (("half", t[half_mask(t)]), ("whole", t[~half_mask(t)])): emit("variant_line", rule=name, window=w, lines=nm, **stat(h))
        for a, h in t.groupby("app"): emit("variant_app", rule=name, window=w, app=a, **stat(h, ci=len(h) > 100))
        if plain is not None:
            b = plain[plain.win == w]
            emit("control_plain", rule=name, window=w, **stat(b)); emit("control_paired", rule=name, window=w, **paired(t, b))
        if pool is not None:
            emit("control_random", rule=name, window=w, **draws(pool[pool.win == w], t))

def cells(sec, A, keys, min_n=60, ci_n=200, **extra):
    for k, g in A.groupby(keys):
        k = k if isinstance(k, tuple) else (k,)
        n = g.y.notna().sum()
        if n < min_n: continue
        r = stat(g, ci=n >= ci_n)
        r["resid"] = float((g.y - g.base).mean()) if "base" in g else None
        emit(sec, **dict(zip(keys, k)), **r, **extra)

def cluster_ols(x, y, days):
    """slope of y on x (with intercept), day-clustered se."""
    ok = np.isfinite(x) & np.isfinite(y); x, y, days = x[ok], y[ok], np.asarray(days)[ok]
    if len(x) < 100 or np.std(x) < 1e-9: return dict(n=int(len(x)))
    xc = x - x.mean(); sxx = (xc ** 2).sum(); b = (xc * y).sum() / sxx; e = y - y.mean() - b * xc
    s = pd.Series(xc * e).groupby(days).sum(); k = len(s)
    se = np.sqrt((s ** 2).sum() * k / max(k - 1, 1)) / sxx
    return dict(n=int(len(x)), days=int(k), slope=float(b), lo95=float(b - 1.96 * se), hi95=float(b + 1.96 * se), sd_x=float(np.std(x)))

# ------------------------------------------------------------------ data
STATS = ["pts", "reb", "ast", "fg3m", "fg3a", "fga", "fgm", "fta", "ftm", "oreb", "dreb", "stl", "blk", "tov", "pf"]
def load_box():
    cols = "nba_player_id::text pid, game_id::text gid, team_id::text tid, game_date::text d, min::float8 mins, " + ",".join(f"{c}::float8 {c}" for c in STATS)
    G = V.q(f"SELECT {cols} FROM nba_stats.player_game_log WHERE game_date>='2023-10-01' AND game_date<='{END}' UNION ALL "
            f"SELECT {cols} FROM nba_stats.player_game_log_postseason WHERE game_date>='2023-10-01' AND game_date<='{END}'")
    G["pid"] = idnum(G.pid); G["gid"] = idnum(G.gid); G["tid"] = idnum(G.tid)
    G = G[G.mins > 0].drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
    G["fg2a"] = G.fga - G.fg3a; G["fg2m"] = G.fgm - G.fg3m
    G["pra"] = G.pts + G.reb + G.ast; G["pr"] = G.pts + G.reb; G["pa"] = G.pts + G.ast; G["ra"] = G.reb + G.ast
    G["stocks"] = G.stl + G.blk; G["fantasy"] = G.pts + 1.2 * G.reb + 1.5 * G.ast + 3 * G.stl + 3 * G.blk - G.tov
    cols = "team_id::text tid, game_id::text gid, game_date::text d, matchup, min::float8 tmin, pts::float8 pts, ast::float8 ast, blk::float8 blk, stl::float8 stl, reb::float8 reb, plus_minus::float8 pm"
    T = V.q(f"SELECT {cols} FROM nba_team.team_game_log WHERE game_date>='2023-10-01' AND game_date<='{END}' UNION ALL "
            f"SELECT {cols} FROM nba_team.team_game_log_postseason WHERE game_date>='2023-10-01' AND game_date<='{END}'")
    T["tid"] = idnum(T.tid); T["gid"] = idnum(T.gid); T = T.drop_duplicates(["tid", "gid"]).reset_index(drop=True)
    T["home"] = T.matchup.astype(str).str.contains(" vs", regex=False)
    return G, T

def load_all():
    STASH = {}
    orig_f = V.features
    def spy_features(*a):
        r = orig_f(*a); STASH["uu"] = np.unique(r.ui.values[r.has.values.astype(bool)]); return r
    V.features = spy_features
    L = U.load(); V.features = orig_f
    L = L[L.d <= END].reset_index(drop=True)
    isg, mu, phi, line, G = U.CAP["last"]
    uu = STASH["uu"]; assert len(uu) == len(mu)
    pos = np.searchsorted(uu, L.ui.values); pos = np.clip(pos, 0, len(uu) - 1)
    L["cpos"] = np.where((uu[pos] == L.ui.values) & L.has.values.astype(bool), pos, -1)
    h = L.cpos.values >= 0; i = L.cpos.values[h]
    chk = V.pover(isg[i], mu[i], phi[i], line[i], G[i])
    emit("check_reprice", legs=int(h.sum()), max_abs_diff=float(np.nanmax(np.abs(chk - L.p_adj.values[h]))), share_equal=float(np.mean(np.abs(chk - L.p_adj.values[h]) < 1e-6)))
    CAL = dict(isg=isg, mu=mu, phi=phi, line=line, G=G)
    # official settlement: only rows where it differs from the box grade stored in x2_legs
    S = V.q(f"SELECT game_date d, app, name_key nk, prop, line, side, status::text status FROM nba_research.x2_settle_legs WHERE status<>box_status AND game_date<='{END}'")
    key = ["d", "app", "nk", "prop", "lk", "side"]
    L["lk"] = np.round(L.line.astype(float) * 100).astype("int64"); S["lk"] = np.round(S.line.astype(float) * 100).astype("int64")
    S = S.drop(columns="line").drop_duplicates(key)
    L = L.merge(S, on=key, how="left")
    m = L.status.notna()
    L.loc[m, "y"] = np.where(L.status[m] == "W", 1.0, np.where(L.status[m] == "L", 0.0, np.nan))
    emit("check_settle", legs=len(L), rows_changed=int(m.sum()))
    L["bp"] = L.bp.astype(object); L["pid"] = L.pid.astype(float)
    # expected minutes actually used by the baseline
    B = V.q(f"SELECT game_date d, player_id pid, exp_min::float8 em FROM nba_research.x2_base2 WHERE game_date BETWEEN '2024-10-01' AND '{END}'").drop_duplicates(["d", "pid"])
    B["pid"] = B.pid.astype(float)
    L = L.merge(B, on=["d", "pid"], how="left")
    ratio = np.clip(L.e_min / np.maximum(L.em, 1.0), .5, 1.8)
    L["eu"] = np.where(L.e_min.notna(), L.em * ratio, L.em)
    L["win"] = window(L.d.values)
    return L, CAL

def eligible(L):
    alt = truthy(L.is_alt)
    keep = L.bp.notna() & L.has.astype(bool) & np.isfinite(L.be) & (L.be > 0) & (L.be < 1.0001) & (
        ((L.app == "prizepicks") & (L["lt"] == "regular") & ~alt)
        | ((L.app == "underdog") & L["lt"].isin(["regular", "higher_payout", "lower_payout"]) & ~alt & (L.mult_src != "default") & L.mult.notna())
        | ((L.app == "betr") & (L["lt"] == "regular"))
        | (L.app.isin(["sleeper", "fliff"]) & (L["lt"] == "regular") & ~alt & L.mult.notna()))
    E = L[keep].copy()
    o = (E.side == "O").values
    E["base"] = np.where(o, E.p_adj, 1 - E.p_adj); E["ev"] = E.base / E.be - 1
    return E.sort_values(["d", "app", "nk", "bp", "line", "side"], kind="stable").reset_index(drop=True)

def reprice(E, CAL, factor):
    """P(side) with the baseline mean multiplied by factor (same distribution and calibration map as the row)."""
    out = np.full(len(E), np.nan); f = np.asarray(factor, float)
    h = (E.cpos.values >= 0) & np.isfinite(f); i = E.cpos.values[h]
    if h.any():
        po = V.pover(CAL["isg"][i], np.maximum(CAL["mu"][i] * f[h], .01), CAL["phi"][i], CAL["line"][i], CAL["G"][i])
        out[h] = np.where(E.side.values[h] == "O", po, 1 - po)
    return out

# ------------------------------------------------------------------ T2 minutes oracle
def t2(L, E, CAL, G, TG, SG, SP):
    box = G.set_index(["pid", "d"])
    def facts(T):
        T = T[~T.bp.astype(str).str.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2"))].copy()
        ix = pd.MultiIndex.from_frame(T[["pid", "d"]])
        rows = box.reindex(ix)
        T["am"] = rows.mins.values; T["gid_"] = rows.gid.values; T["tid_"] = rows.tid.values
        T["stat"] = np.nan
        for p in T.bp.astype(str).unique():
            if p in box.columns:
                s = (T.bp.astype(str) == p).values; T.loc[s, "stat"] = rows[p].values[s]
        T = T[T.am.notna() & T.eu.notna() & (T.eu > 0) & T.stat.notna() & (T.cpos >= 0)].copy()
        T["po"] = reprice(T, CAL, T.am / T.eu)
        T["mu"] = CAL["mu"][T.cpos.values]; T["rate"] = T.mu / T.eu
        T["min_part"] = T.rate * (T.am - T.eu); T["stat_cf"] = T.stat - T.min_part
        T["over"] = T.am - T.eu
        return T
    # ---- context for the breakdown
    opp = TG.merge(TG[["gid", "tid", "pts"]].rename(columns=dict(tid="otid", pts="opts")), on="gid"); opp = opp[opp.tid != opp.otid]
    margin = opp.assign(m=(opp.pts - opp.opts).abs()).drop_duplicates("gid").set_index("gid").m
    otg = TG.groupby("gid").tmin.max() > 242
    played = set(zip(G.gid, G.pid))
    SPx = SP.copy(); SPx["tid"] = idnum(SPx.team_id); SPx["gid"] = SPx.game_id
    cand = SPx[(SPx.min_l10 >= 20)]
    cand = cand[[(g, p) not in played for g, p in zip(cand.gid, cand.pid)]]
    late = cand[~cand.inj.isin(["Out", "Doubtful"])].groupby(["gid", "tid"]).pid.apply(set).to_dict()
    gx = G.merge(SPx[["gid", "pid", "min_l10"]], on=["gid", "pid"], how="left")
    ft = gx[(gx.min_l10 >= 20) & (gx.pf >= 5) & (gx.mins < gx.min_l10 - 4)].groupby(["gid", "tid"]).pid.apply(set).to_dict()
    nxt = {}
    for pid, g in G.groupby("pid", sort=False):
        ds = g.d.values; m = g.mins.values
        for k in range(len(ds)):
            w = m[k + 1:k + 4]
            if len(w) >= 2: nxt[(pid, ds[k])] = float(w.mean())
    def breakdown(T):
        ot = T.gid_.map(otg).fillna(False).astype(bool).values
        blow = (T.gid_.map(margin) >= 15).values
        lt = np.array([bool(late.get((g, t), set()) - {p}) for g, t, p in zip(T.gid_, T.tid_, T.pid)])
        fo = np.array([bool(ft.get((g, t), set()) - {p}) for g, t, p in zip(T.gid_, T.tid_, T.pid)])
        ru = np.array([(nxt.get((p, d), np.nan) - e) >= 3 for p, d, e in zip(T.pid, T.d, T.eu)])
        return dict(overtime=ot, late_teammate_absence=lt, blowout=blow, teammate_foul_trouble=fo, role_up=ru)
    def diag(name, T):
        T = facts(T)
        for w in WINS:
            t = T[(T.win == w) & T.y.notna()]
            if len(t) < 50: continue
            u = (t.side == "U").values
            los = t[(t.y == 0) & u]; win = t[(t.y == 1) & u]
            if not len(los) or not len(win): continue
            emit("t2_oracle", rule=name, window=w, legs=len(t), days=int(t.d.nunique()), hit=t.y.mean(), box_agrees=float(((t.stat < t.line) == (t.y == 1))[u & (np.abs(t.stat - t.line) > 1e-6)].mean()),
                 losers=len(los), loser_over_min=los.over.mean(), winner_over_min=win.over.mean(),
                 losers_flip_if_min_expected=float((los.stat_cf < los.line).mean()), winners_flip_if_min_expected=float((win.stat_cf > win.line).mean()),
                 losers_over4=float((los.over >= 4).mean()), winners_over4=float((win.over >= 4).mean()), winners_under4=float((win.over <= -4).mean()),
                 losers_oracle_below_be=float((los.po < los.be).mean()), winners_oracle_below_be=float((win.po < win.be).mean()),
                 hit_if_min_expected=float((t.stat_cf < t.line)[u].mean()),
                 hit_oracle_keeps=float(t.y[t.po >= t.be].mean()), share_oracle_keeps=float((t.po >= t.be).mean()))
            for grp, h in (("all", t), ("losers", los), ("winners", win)):
                emit("t2_gap", rule=name, window=w, group=grp, n=len(h), line_minus_mean=(h.line - h.mu).mean(), line_minus_stat=(h.line - h.stat).mean(),
                     stat_minus_mean=(h.stat - h.mu).mean(), minutes_part=h.min_part.mean(), rate_part=(h.stat - h.mu - h.min_part).mean(), over_min=h.over.mean())
            br = breakdown(los); over4 = (los.over >= 4).values
            br_all = breakdown(t)
            left = over4.copy()
            for cat, mask in br.items():
                emit("t2_breakdown", rule=name, window=w, cause=cat, share_of_all_legs=float(br_all[cat].mean()), share_of_losers=float(mask.mean()),
                     share_of_over4_losers=float(mask[over4].mean()) if over4.any() else None, first_cause_share_of_over4=float((left & mask).sum() / max(over4.sum(), 1)),
                     hit_when_present=float(t.y[br_all[cat]].mean()) if br_all[cat].any() else None,
                     hit_when_absent=float(t.y[~br_all[cat]].mean()) if (~br_all[cat]).any() else None)
                left = left & ~mask
            emit("t2_breakdown", rule=name, window=w, cause="other", first_cause_share_of_over4=float(left.sum() / max(over4.sum(), 1)), over4_losers=int(over4.sum()), losers=len(los))
        return T
    frozen = {}
    frozen["PP_top20"] = U.rule(U.pool(L), "orig"); frozen["PP_top10"] = U.rule(U.pool(L), "n10")
    pp = E[(E.app == "prizepicks") & (E.side == "U")]
    frozen["PP_reb_top7"] = pick(pp[pp.bp == "reb"], "base", 7)
    frozen["PP_thin_top5"] = pick(pp[pp.bp.isin(["blk", "stl", "stocks", "tov", "oreb", "dreb", "pf", "fta", "ftm", "fg2a", "fg2m", "fg3a", "fga", "fgm", "fantasy"])], "base", 5)
    ud = E[(E.app == "underdog") & (E.side == "U") & (E.ltype == "regular") & E.p_mkt.notna()]
    frozen["UD_mkt_pra_reb_pts_top5"] = pd.concat([pick(ud[ud.bp == p], "p_mkt", 5) for p in ("pra", "reb", "pts")])
    bt = V.q(f"SELECT d::text d, nk, prop, line, hp::float8 hpb FROM nba_research.x2_betr_under_legs WHERE side='U' AND hp IS NOT NULL AND d<='{END}'")
    bt = bt.sort_values(["d", "hpb", "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
    bt = bt[bt.groupby("d").cumcount() < 5].copy(); bt["lk"] = np.round(bt.line.astype(float) * 100).astype("int64")
    b = L[(L.app == "betr") & (L.side == "U") & (L.ltype == "regular")].drop_duplicates(["d", "nk", "prop", "lk"])
    frozen["Betr_top5"] = b.merge(bt[["d", "nk", "prop", "lk"]], on=["d", "nk", "prop", "lk"], how="inner")
    for name, T in frozen.items(): diag(name, T); log("t2", name, len(T))
    # whole pool (PP regular Unders), and oracle re-selection (diagnostic, uses future minutes)
    A = diag("PP_pool_all_U", pp.drop_duplicates(["d", "nk", "bp", "line"]))
    for w in WINS:
        a = A[(A.win == w) & A.y.notna()]
        if not len(a): continue
        o = pick(a.assign(kk=a.po), "kk", 20); f = pick(a.assign(kk=a.base), "kk", 20)
        emit("t2_reselect", window=w, rule="top20_by_oracle_minutes", **stat(o)); emit("t2_reselect", window=w, rule="top20_by_expected_minutes", **stat(f))
        e = (a.stat - a.mu) / np.sqrt(np.maximum(a.mu, .25)); er = (a.stat - a.mu - a.min_part) / np.sqrt(np.maximum(a.mu, .25))
        one = a.assign(e=e, er=er).drop_duplicates(["d", "pid", "bp"])
        emit("t2_variance", window=w, n=len(one), var_error=one.e.var(), var_error_oracle_minutes=one.er.var(), share_explained=1 - one.er.var() / one.e.var())
        for bpn, h in one.groupby("bp"):
            if len(h) > 300: emit("t2_variance_prop", window=w, prop=bpn, n=len(h), share_explained=1 - h.er.var() / h.e.var())
    # minutes accuracy: base2, availability-adjusted, baseline v2 day layer
    v2 = V.q(f"SELECT game_date d, player_id pid, exp_min::float8 v2 FROM nba_research.x2_baseline_v2_rows WHERE layer='D' AND game_date<='{END}'").drop_duplicates(["d", "pid"])
    v2["pid"] = v2.pid.astype(float)
    m = E.drop_duplicates(["d", "pid"])[["d", "pid", "em", "eu", "win"]].merge(v2, on=["d", "pid"], how="left")
    m["am"] = box.mins.reindex(pd.MultiIndex.from_frame(m[["pid", "d"]])).values
    m = m.dropna(subset=["am", "em", "eu", "v2"])
    for w, h in m.groupby("win"):
        for nm in ("em", "eu", "v2"):
            x = h.am - h[nm]
            emit("t2_min_acc", window=w, model=dict(em="base2", eu="base2+availability", v2="baseline_v2_day")[nm], n=len(h), mae=x.abs().mean(), bias=x.mean(),
                 over4=float((x >= 4).mean()), under4=float((x <= -4).mean()))

# ------------------------------------------------------------------ T3 cross-app lines
def t3(L, E):
    main = L[L.ltype.isin(["regular", "higher", "lower"]) & L.bp.notna() & ~truthy(L.is_alt)][["d", "nk", "bp", "app", "line", "snap"]].copy()
    main = main.drop_duplicates(["d", "nk", "bp", "app"])
    main["ts"] = (pd.to_datetime(main.snap, utc=True, format="ISO8601") - pd.Timestamp("2024-01-01", tz="UTC")).dt.total_seconds()
    P = E[E.ltype.isin(["regular", "higher", "lower"])].copy()
    P = P.sort_values(["d", "app", "nk", "bp", "side"], kind="stable").drop_duplicates(["d", "app", "nk", "bp", "side"]).reset_index(drop=True)
    P["rid"] = np.arange(len(P))
    P["ts"] = (pd.to_datetime(P.snap, utc=True, format="ISO8601") - pd.Timestamp("2024-01-01", tz="UTC")).dt.total_seconds()
    J = P[["rid", "d", "nk", "bp", "app", "line", "ts", "side"]].merge(main[["d", "nk", "bp", "app", "line", "ts"]].rename(columns=dict(app="app_b", line="line_b", ts="ts_b")), on=["d", "nk", "bp"])
    J = J[(J.app != J.app_b) & ((J.ts - J.ts_b).abs() <= 1800)]
    J["adv"] = np.where(J.side == "U", J.line - J.line_b, J.line_b - J.line)
    g = J.groupby("rid").adv.agg(["min", "median", "size"])
    P["best_adv"] = g["min"].reindex(P.rid).values; P["med_adv"] = g["median"].reindex(P.rid).values; P["n_other"] = g["size"].reindex(P.rid).values
    X = J.merge(P[["rid", "y", "be", "base", "win"]], on="rid")
    for thr in (0.5, 1.5):
        cells("t3_pair", X[X.adv >= thr - 1e-9].assign(thr=thr), ["thr", "win", "side", "app", "app_b"], min_n=80)
        cells("t3_pair_mirror", X[X.adv <= -thr + 1e-9].assign(thr=thr), ["thr", "win", "side", "app", "app_b"], min_n=80)
    Q = P[P.n_other.notna()]
    cells("t3_best", Q.assign(b=np.where(Q.best_adv >= 1.5, "best_by_1.5+", np.where(Q.best_adv >= .5 - 1e-9, "best_by_0.5-1", np.where(Q.med_adv <= -.5 + 1e-9, "worse", "other")))), ["win", "side", "app", "b"], min_n=80)
    # does the gap explain anything the baseline does not already?
    sd = np.sqrt(np.maximum(CAL_MU(Q), .25) * 1.5)
    for (w, side, app), ix in Q.groupby(["win", "side", "app"]).indices.items():
        h = Q.iloc[ix]; ok = h.y.notna().values
        emit("t3_resid", window=w, side=side, app=app, **cluster_ols((h.med_adv.values / sd[ix])[ok], (h.y - h.base).values[ok], h.d.values[ok]))
    for name, side in (("T3B_bestline_U", "U"), ("T3C_bestline_O", "O")):
        pool = Q[Q.side == side]; S = pool[pool.best_adv >= .5 - 1e-9]
        T = pick(S, "ev", 10)
        report(name, T, plain=pick(pool, "ev", 10), pool=S)
        for app in ("prizepicks", "underdog", "betr", "sleeper", "fliff"):
            A = S[S.app == app]
            if not len(A): continue
            t = pick(A, "ev", 10); b = pick(pool[pool.app == app], "ev", 10)
            for w in WINS:
                emit("t3_app_top10", rule=name, window=w, app=app, **stat(t[t.win == w]))
                emit("t3_app_top10_plain", rule=name, window=w, app=app, **stat(b[b.win == w]))

CAL_ARR = {}
def CAL_MU(T):
    c = T.cpos.values; return np.where(c >= 0, CAL_ARR["mu"][np.maximum(c, 0)], np.nan)

# ------------------------------------------------------------------ T4 markets books stopped offering
def t4(L, E):
    cut = "2026-10-16"
    E = E.assign(per=np.where(E.d <= "2026-06-30", "before", np.where(E.d >= cut, "after", "pre")))
    E = E[E.per != "pre"]
    groups = dict(blocks=E.bp == "blk", lowmin=E.eu < 12, personal_fouls=E.bp == "pf", turnovers=E.bp == "tov",
                  steals_stocks=E.bp.isin(["stl", "stocks"]), control_points=E.bp.isin(["pts", "pr", "pa"]) & (E.eu >= 12))
    one = {k: E[m].drop_duplicates(["app", "d", "nk", "bp", "line", "side"]) for k, m in groups.items()}
    for k, h in one.items():
        for (app, side, per), g in h.groupby(["app", "side", "per"]):
            if g.y.notna().sum() < 40: continue
            emit("t4_cells", group=k, app=app, side=side, period=per, priced_share=float(g.p_mkt.notna().mean()), per_day=len(g) / g.d.nunique(), resid=float((g.y - g.base).mean()), **stat(g))
        for (per, pr), g in h.assign(pr=h.p_mkt.notna()).groupby(["per", "pr"]):
            for side, s in g.groupby("side"):
                if s.y.notna().sum() >= 40: emit("t4_priced", group=k, side=side, period=per, priced=bool(pr), resid=float((s.y - s.base).mean()), **stat(s))
    c = one["control_points"]
    for k, h in one.items():
        if k == "control_points" or "after" not in set(h.per): continue
        for side in ("U", "O"):
            for app in ["ALL"] + sorted(h.app.unique()):
                hh = h[(h.side == side) & ((h.app == app) | (app == "ALL"))]; cc = c[(c.side == side) & (c.app.isin(hh.app.unique()))]
                hh, cc = hh[hh.y.notna()], cc[cc.y.notna()]
                if min((hh.per == "after").sum(), (hh.per == "before").sum()) < 80: continue
                for metric in ("roi", "resid"):
                    f = (lambda x: x.y / x.be - 1) if metric == "roi" else (lambda x: x.y - x.base)
                    tot = 0.; boots = 0.
                    for frame, sg in ((hh, 1), (cc, -1)):
                        for per, sp in (("after", 1), ("before", -1)):
                            x = frame[frame.per == per]; t = f(x).groupby(x.d).agg(["sum", "size"])
                            tot += sg * sp * t["sum"].sum() / t["size"].sum(); boots = boots + sg * sp * boot_days(t)
                    emit("t4_did", group=k, side=side, app=app, metric=metric, did=float(tot), lo95=float(np.quantile(boots, .025)), hi95=float(np.quantile(boots, .975)),
                         n_after=int((hh.per == "after").sum()), n_before=int((hh.per == "before").sum()))
    Uu = E[E.side == "U"]
    for name, S in (("T4A_blk_U", Uu[Uu.bp == "blk"]), ("T4B_lowmin_U", Uu[Uu.eu < 12])):
        T = pick(S, "ev", 10)
        # final window of this test is after the cut only (E already drops the pre-cut days of 2026-27)
        report(name, T, plain=pick(Uu, "ev", 10), pool=S)

# ------------------------------------------------------------------ T7 arena scorer effect
ARENA_STATS = ["ast", "blk", "stl", "reb"]
def arena_factors(TG, dates):
    """as-of per (home team, date): totals in the team's home games / totals in its road games, games strictly before the date,
    current + previous season, shrunk n/(n+41). F_home uses the home team's own stat only."""
    T = TG.merge(TG[["gid", "tid"] + ARENA_STATS].rename(columns={c: f"o_{c}" for c in ["tid"] + ARENA_STATS}), on="gid")
    T = T[T.tid != T.o_tid].sort_values("d")
    seas0 = lambda d: f"{int(d[:4]) - 1 if d[5:7] < '07' else int(d[:4])}"
    out = []
    by = {t: g for t, g in T.groupby("tid")}
    for tid, g in by.items():
        d = g.d.values.astype(str); home = g.home.values.astype(bool)
        tot = {s: (g[s] + g[f"o_{s}"]).values.astype(float) for s in ARENA_STATS}; own = {s: g[s].values.astype(float) for s in ARENA_STATS}
        for day in dates:
            y0 = int(seas0(day)); lo = np.searchsorted(d, f"{y0 - 1}-07-01"); hi = np.searchsorted(d, day)
            h = home[lo:hi]; nh = int(h.sum()); nr = int((~h).sum())
            r = dict(d=day, htid=tid, n_home=nh)
            for s in ARENA_STATS:
                for nm, arr in (("tot", tot[s][lo:hi]), ("own", own[s][lo:hi])):
                    if nh >= 5 and nr >= 5 and arr[~h].mean() > 0:
                        n = min(nh, nr); r[f"{nm}_{s}"] = 1 + (arr[h].mean() / arr[~h].mean() - 1) * n / (n + 41)
                    else: r[f"{nm}_{s}"] = 1.0
            out.append(r)
    return pd.DataFrame(out)

def residual_tests(sec, E, fcol, G, extra_rows):
    """stat - mean explained by mean*(factor-1)?  slope 1 = factor fully real and missing from the baseline."""
    box = G.set_index(["pid", "d"])
    one = E.drop_duplicates(["d", "pid", "bp"]).copy()
    one = one[(one.cpos >= 0) & one.bp.isin(box.columns) & one[fcol].notna()]
    rows = box.reindex(pd.MultiIndex.from_frame(one[["pid", "d"]]))
    one["stat"] = np.nan
    for p in one.bp.unique():
        s = (one.bp == p).values; one.loc[s, "stat"] = rows[p].values[s]
    one = one[one.stat.notna()]
    mu = CAL_MU(one)
    y = (one.stat.values - mu) / np.sqrt(np.maximum(mu, .25)); x = mu * (one[fcol].values - 1) / np.sqrt(np.maximum(mu, .25))
    one = one.assign(yy=y, xx=x)
    for label, mask in extra_rows(one):
        for w in WINS:
            h = one[mask & (one.win == w)]
            if len(h): emit(sec, group=label, window=w, factor=fcol, **cluster_ols(h.xx.values, h.yy.values, h.d.values), sd_factor=float(h[fcol].std()))

def factor_selection(names, E, CAL, props, fcol):
    pool0 = E[E.bp.isin(props) & E[fcol].notna() & (E.cpos >= 0)].copy()
    pool0["pf_"] = reprice(pool0, CAL, pool0[fcol].values); pool0["evf"] = pool0.pf_ / pool0.be - 1
    emit("factor_shift", rule=names[0], mean_abs_dp=float(np.nanmean(np.abs(pool0.pf_ - pool0.base))), share_dp_over_1pt=float(np.nanmean(np.abs(pool0.pf_ - pool0.base) > .01)), legs=len(pool0))
    for name, side in zip(names, ("U", "O")):
        S = pool0[pool0.side == side]
        T = pick(S, "evf", 10)
        report(name, T, plain=pick(S, "ev", 10), pool=S)
        x = T[["d", "nk"]].merge(pick(S, "ev", 10)[["d", "nk"]], on=["d", "nk"])
        emit("factor_overlap", rule=name, share_same_as_plain=len(x) / max(len(T), 1))
        for w in WINS:
            s = S[(S.win == w)]
            b = np.where(s[fcol] > 1.02, "factor>1.02", np.where(s[fcol] < .98, "factor<0.98", "mid"))
            cells("factor_bucket", s.assign(b=b, rule=name, w=w), ["rule", "w", "b"])

def t7(E, CAL, G, TG, SG):
    F = arena_factors(TG, sorted(E.d.unique()))
    X = E.copy(); X["gidn"] = idnum(X.game_id)
    home = TG[TG.home].drop_duplicates("gid").set_index("gid").tid
    X["htid"] = X.gidn.map(home)
    sg = SG[["d", "gid", "home_team_id"]].copy(); sg["gidn"] = idnum(sg.gid); sg["h2"] = idnum(sg.home_team_id)
    X = X.merge(sg[["d", "gidn", "h2"]].drop_duplicates(["d", "gidn"]), on=["d", "gidn"], how="left"); X["htid"] = X.htid.fillna(X.h2)
    X = X.merge(F, on=["d", "htid"], how="left")
    X["f_arena"] = np.nan; X["f_home"] = np.nan
    ih = truthy(X.is_home).values
    for s in ARENA_STATS:
        m = (X.bp == s).values
        X.loc[m, "f_arena"] = X.loc[m, f"tot_{s}"]
        X.loc[m, "f_home"] = np.where(ih[m], X.loc[m, f"own_{s}"], np.nan)
    emit("factor_cov", test="T7", legs=int(X.bp.isin(ARENA_STATS).sum()), with_factor=int(X.f_arena.notna().sum()))
    for s in ARENA_STATS:
        v = F[f"tot_{s}"]; emit("factor_spread", stat=s, p05=v.quantile(.05), p50=v.median(), p95=v.quantile(.95))
    Y = X[X.bp.isin(ARENA_STATS)]
    for f in ("f_arena", "f_home"):
        residual_tests("t7_resid", Y, f, G, lambda o: [(s, (o.bp == s).values) for s in ARENA_STATS] + [("pooled", np.ones(len(o), bool))])
    factor_selection(("T7A_arena_U", "T7B_arena_O"), X, CAL, ARENA_STATS, "f_arena")

# ------------------------------------------------------------------ T12 referee crew
def t12(E, CAL, G, SG):
    sg = SG.copy(); sg["gidn"] = idnum(sg.gid)
    for k in ("pts", "fta", "pf"):
        base = sg[f"crew_{k}"] - sg[f"crew_{k}_vs_lg"]
        sg[f"f_{k}"] = np.where(base > 0, sg[f"crew_{k}"] / base, np.nan)
    X = E.copy(); X["gidn"] = idnum(X.game_id)
    X = X.merge(sg[["d", "gidn", "f_pts", "f_fta", "f_pf", "ref_src"]].drop_duplicates(["d", "gidn"]), on=["d", "gidn"], how="left")
    pts, ft = ["pts", "pra", "pr", "pa", "fantasy"], ["fta", "ftm"]
    X["f_ref"] = np.where(X.bp.isin(pts), X.f_pts, np.where(X.bp.isin(ft), X.f_fta, np.where(X.bp == "pf", X.f_pf, np.nan)))
    emit("factor_cov", test="T12", legs=int(X.bp.isin(pts + ft + ["pf"]).sum()), with_factor=int(X.f_ref.notna().sum()))
    for k in ("pts", "fta", "pf"):
        v = sg[f"f_{k}"]; emit("factor_spread", stat="crew_" + k, p05=v.quantile(.05), p50=v.median(), p95=v.quantile(.95))
    for s, h in sg.groupby("ref_src"): emit("t12_src", ref_src=s, games=len(h), first=h.d.min(), last=h.d.max())
    Y = X[X.bp.isin(pts + ft + ["pf"])]
    residual_tests("t12_resid", Y, "f_ref", G, lambda o: [("pts", (o.bp == "pts").values), ("points_combos", o.bp.isin(pts).values),
                                                            ("fta_ftm", o.bp.isin(ft).values), ("pf", (o.bp == "pf").values)])
    factor_selection(("T12A_ref_U", "T12B_ref_O"), X, CAL, pts + ft + ["pf"], "f_ref")

# ------------------------------------------------------------------ T13 / T14 where the LESS edge lives
def t13_14(L, E, SP, SG):
    sp = SP[["d", "pid", "team_id", "game_id", "min_l10", "usg_l10", "days_rest"]].drop_duplicates(["d", "pid"])
    X = E.merge(sp.rename(columns=dict(team_id="s_tid", game_id="s_gid")), on=["d", "pid"], how="left")
    sg = SG.drop_duplicates(["d", "gid"])[["d", "gid", "slate_games", "post_allstar", "is_playoffs", "is_playin", "home_team_id", "home_win_pct_std", "away_win_pct_std"]]
    X = X.merge(sg.rename(columns=dict(gid="s_gid")), on=["d", "s_gid"], how="left")
    ishome = idnum(X.s_tid) == idnum(X.home_team_id)
    X["own_wp"] = np.where(ishome, X.home_win_pct_std, X.away_win_pct_std); X["opp_wp"] = np.where(ishome, X.away_win_pct_std, X.home_win_pct_std)
    X["tier"] = np.where((X.usg_l10 >= .27) & (X.min_l10 >= 30), "star", np.where(X.min_l10 >= 28, "starter", np.where(X.min_l10.notna(), "role", "na")))
    wp = lambda s: np.where(s < .35, "<.35", np.where(s > .65, ">.65", np.where(s.notna(), ".35-.65", "na")))
    X["team_std"] = wp(X.own_wp); X["opp_std"] = wp(X.opp_wp)
    X["slate"] = np.where(X.slate_games <= 4, "1-4", np.where(X.slate_games <= 8, "5-8", np.where(X.slate_games.notna(), "9+", "na")))
    dow = pd.to_datetime(X.d).dt.dayofweek; X["dow"] = dow.map(dict(enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])))
    X["month"] = X.d.str[5:7]; X["season"] = U.season(X.d.values)
    # PRE-READ RECORD, 2026-12-24, committed before any 2026-27 result of this script was computed (only R6=dev had run).
    # Registered variants are the VARIANTS dict above, unchanged since commit 85f327df.
    # BUG FIXED HERE: days_rest already equals (days since last game - 1), so back-to-back is 0, not 1. The first dev run
    # therefore measured one day of rest under T14A_b2b_U and mislabelled the T13 rest cells. Text of T14A is unchanged.
    # Also known: T2 overtime flag is wrong (team min is game length 48/53, threshold 242 never fires); not patched.
    # Dev / val flat ROI seen so far (%): T4A -6.8/-3.1, T4B -9.8/+3.8, T7A +1.9/+5.5, T7B -3.8/-0.5, T12A -2.3/-0.6,
    # T12B -3.4/+1.9, T13A -0.0/+5.6, T13B +3.1/+5.2, T14B +1.1/+7.0, T14C +11.2/+3.8, T3B -0.9/+0.6, T3C -3.1/-3.4,
    # T10A +0.3 (in-sample)/-3.4. T14A corrected values are unseen.
    X["rest0"] = np.where(X.days_rest == 0, "b2b", np.where(X.days_rest == 1, "1day", np.where(X.days_rest.notna(), "2+", "na")))
    last3 = ((X.d >= "2025-03-23") & (X.d <= "2025-04-13")) | ((X.d >= "2026-03-22") & (X.d <= "2026-04-12"))
    po = truthy(X.is_playoffs) | truthy(X.is_playin)
    X["phase"] = np.where(po, "playoffs", np.where(last3, "last3weeks", np.where(truthy(X.post_allstar), "post_asb_other", "pre_asb")))
    Uu = X[X.side == "U"]
    plain = pick(Uu, "ev", 10)
    A = Uu.drop_duplicates(["app", "d", "nk", "bp", "line"])
    top = U.rule(U.pool(L), "orig")[["d", "nk", "prop", "line"]].drop_duplicates()
    T20 = Uu[Uu.app == "prizepicks"].drop_duplicates(["d", "nk", "prop", "line"]).merge(top, on=["d", "nk", "prop", "line"])
    for dim in ("tier", "slate", "dow", "team_std", "opp_std", "month", "phase", "rest0"):
        cells("t13_pool", A.assign(dim=dim, v=A[dim]), ["dim", "v", "win"])
        cells("t13_pool_app", A.assign(dim=dim, v=A[dim]), ["dim", "v", "win", "app"], min_n=150)
        cells("t13_pp20", T20.assign(dim=dim, v=T20[dim]), ["dim", "v", "win"], min_n=40)
    cells("t13_season_phase", A, ["season", "phase"]); cells("t13_season_month", A, ["season", "month"]); cells("t13_season_rest", A, ["season", "rest0"])
    Oo = X[X.side == "O"].drop_duplicates(["app", "d", "nk", "bp", "line"])
    cells("t13_over_tier", Oo, ["tier", "win"]); cells("t13_over_rest", Oo, ["rest0", "win"])
    specs = (("T13A_star_U", Uu.tier == "star"), ("T13B_role_U", Uu.tier == "role"), ("T14A_b2b_U", Uu.rest0 == "b2b"),
             ("T14B_last3w_U", Uu.phase == "last3weeks"), ("T14C_playoffs_U", Uu.phase == "playoffs"))
    for name, m in specs:
        S = Uu[m]; T = pick(S, "ev", 10)
        b = plain[plain.d.isin(set(S.d))]
        report(name, T, plain=b, pool=S)

# ------------------------------------------------------------------ T10 line-move prediction
def t10(L, SP):
    T = V.q("SELECT game_date d, app, pid, prop, team, stat::float8 stat, line_w::float8 line_w, line_c::float8 line_c, line_m::float8 line_m, "
            "mu_o_w::float8 mo, mu_u_w::float8 mu_, pm_w::float8 pm, mtt_w::float8 mtt_w, mtt_c::float8 mtt_c FROM nba_research.x2_timing_legs "
            f"WHERE line_w IS NOT NULL AND game_date<='{END}'")
    T["pid"] = T.pid.astype(float)
    for w_, g in T.assign(w=window(T.d.values)).groupby(["w", "app"]):
        both = g.line_c.notna()
        emit("t10_cov", window=w_[0], app=w_[1], rows=len(g), with_close=int(both.sum()), moved=int((both & ((g.line_c - g.line_w).abs() > 1e-6)).sum()),
             days=int(g.d.nunique()), median_min_before_tip_window=g.mtt_w.median(), median_min_before_tip_close=g.mtt_c.median())
    # baseline mean, official-settlement overrides, injury context
    base = L[L.cpos >= 0].drop_duplicates(["d", "pid", "prop"])
    base = base.assign(adj=CAL_MU(base))[["d", "pid", "prop", "adj"]]
    T = T.merge(base, on=["d", "pid", "prop"], how="left")
    sp = SP[["d", "pid", "tm_vac_min_w", "inj"]].drop_duplicates(["d", "pid"])
    T = T.merge(sp, on=["d", "pid"], how="left")
    med_others = np.full(len(T), np.nan)
    piv = T.drop_duplicates(["d", "pid", "prop", "app"]).pivot_table(index=["d", "pid", "prop"], columns="app", values="line_w", aggfunc="first")
    arr = piv.reindex(pd.MultiIndex.from_frame(T[["d", "pid", "prop"]])).values.astype(float)
    for j, a in enumerate(piv.columns):
        s = (T.app == a).values
        if s.any() and arr.shape[1] > 1:
            o = np.delete(arr[s], j, axis=1); has = np.isfinite(o).any(1); v = np.full(len(o), np.nan)
            if has.any(): v[has] = np.nanmedian(o[has], axis=1)
            med_others[s] = v
    sc = np.sqrt(np.maximum(T.line_w.values, .5) + 1)
    f = dict(gap=np.clip((T.adj.values - T.line_w.values) / sc, -3, 3), other=np.clip((med_others - T.line_w.values) / sc, -3, 3),
             sharp=(T.pm.values - .5) * 5, vac=T.tm_vac_min_w.values / 100, quest=np.where(T.inj.eq("Questionable"), 1.0, 0.0),
             size=np.log(np.maximum(T.line_w.values, .5)) / 3)
    cols = []; names = []
    for k, v in f.items():
        v = np.asarray(v, float); miss = ~np.isfinite(v); cols.append(np.where(miss, 0, v)); names.append(k)
        if k in ("gap", "other", "sharp"): cols.append(miss.astype(float)); names.append(k + "_missing")
    for a in ("underdog", "betr", "sleeper", "fliff"): cols.append((T.app == a).astype(float).values); names.append(a)
    X = np.column_stack([np.ones(len(T))] + cols); names = ["const"] + names
    mv = (T.line_c - T.line_w).values; moved = np.isfinite(mv) & (np.abs(mv) > 1e-6); up = (mv > 0).astype(float)
    tr = moved & (T.d.values <= "2026-01-31")
    prior = np.zeros(X.shape[1])
    b = V.newton(X[tr], up[tr], np.ones(tr.sum()), prior, 5.0)
    emit("t10_model", train_rows=int(tr.sum()), **{f"b_{n_}": float(v) for n_, v in zip(names, b)})
    T["p_up"] = expit(X @ b); T["win"] = window(T.d.values)
    for w in WINS:
        m = moved & (T.win.values == w)
        if m.sum() < 50: continue
        pred = T.p_up.values > .5; conf = np.abs(T.p_up.values - .5) >= .15
        sh = T.pm.values; hs = m & np.isfinite(sh) & (np.abs(sh - .5) > 1e-6)
        gp = m & np.isfinite(T.adj.values); oth = m & np.isfinite(med_others) & (np.abs(med_others - T.line_w.values) > 1e-6)
        emit("t10_dir", window=w, moved=int(m.sum()), share_up=float(up[m].mean()), acc_model=float((pred[m] == up[m]).mean()),
             acc_majority=float(max(up[m].mean(), 1 - up[m].mean())), share_confident=float(conf[m].mean()),
             acc_confident=float((pred[m & conf] == up[m & conf]).mean()) if (m & conf).any() else None,
             acc_sharp=float(((sh[hs] > .5) == up[hs]).mean()) if hs.any() else None, n_sharp=int(hs.sum()),
             acc_gap=float(((T.adj.values[gp] > T.line_w.values[gp]) == up[gp]).mean()) if gp.any() else None,
             acc_other_apps=float(((med_others[oth] > T.line_w.values[oth]) == up[oth]).mean()) if oth.any() else None, n_other=int(oth.sum()),
             share_of_all_window_lines_that_move=float(moved[T.win.values == w].sum() / max(T.line_c[T.win.values == w].notna().sum(), 1)))
    # trade at the window line
    ov = L[L.status.notna()].drop_duplicates(["d", "app", "pid", "prop", "lk", "side"])[["d", "app", "pid", "prop", "lk", "side", "status"]]
    T["lk"] = np.round(T.line_w * 100).astype("int64")
    def legs(sidev, mask, score):
        t = T[mask].copy(); t["side"] = sidev[mask]; t["score"] = score[mask]
        o = (t.side == "O").values; t["line"] = t.line_w
        mult = np.where(o, t.mo, t.mu_)
        t["be"] = np.where(t.app == "prizepicks", 6 ** (-1 / 3), np.where(t.app == "betr", .5425, np.where(t.app == "underdog", .5345 / np.where(np.isfinite(mult) & (mult > 0), mult, 1),
                    np.where(np.isfinite(mult) & (mult > 1), 1 / np.where(mult > 0, mult, 1), np.nan))))
        t["y"] = np.where(t.stat.isna() | ((t.stat - t.line).abs() < 1e-6), np.nan, ((t.stat > t.line) == o).astype(float))
        t = t.merge(ov, on=["d", "app", "pid", "prop", "lk", "side"], how="left")
        t.loc[t.status.notna(), "y"] = t.status.map(dict(W=1.0, L=0.0))[t.status.notna()]
        t = t[np.isfinite(t.be)]
        t["nk"] = t.pid.astype("int64").astype(str); t["bp"] = t["prop"]
        return t
    side = np.where(T.p_up.values > .5, "O", "U")
    A = legs(side, np.abs(T.p_up.values - .5) >= .15, np.abs(T.p_up.values - .5))
    S = per_app_pick(A, "score", 10)
    # plain control: same candidate legs, opposite side; random side = average of both
    opp = legs(np.where(side == "O", "U", "O"), np.abs(T.p_up.values - .5) >= .15, np.abs(T.p_up.values - .5))
    key = ["d", "app", "pid", "prop"]
    both = pd.concat([S, opp.merge(S[key], on=key)])
    report("T10A_move", S, plain=both)
    for w in WINS:
        s = S[S.win == w]; m = np.abs(s.line_c - s.line_w) > 1e-6
        if len(s):
            emit("t10_trade", window=w, legs=len(s), share_line_moved=float(m.mean()), moved_our_way=float(((s.line_c > s.line_w) == (s.side == "O"))[m].mean()) if m.any() else None,
                 under_share=float((s.side == "U").mean()))
        for (mv_, h) in (("moved_for", s[m & ((s.line_c > s.line_w) == (s.side == "O"))]), ("moved_against", s[m & ((s.line_c > s.line_w) != (s.side == "O"))]), ("no_move", s[~m])):
            emit("t10_hindsight", window=w, group=mv_, **stat(h, ci=False))
    hs = np.isfinite(T.pm.values) & (np.abs(T.pm.values - .5) >= .05)
    C = per_app_pick(legs(np.where(T.pm.values > .5, "O", "U"), hs, np.abs(T.pm.values - .5)), "score", 10)
    for w in WINS: emit("t10_sharp_rule", window=w, **stat(C[C.win == w]))

# ------------------------------------------------------------------ main
def main():
    signal.alarm(int(os.environ.get("MAX_MIN", "40")) * 60)
    emit("variants", **VARIANTS, note=PLAIN_NOTE)
    L, CAL = load_all(); CAL_ARR.update(CAL); log("legs", len(L), L.d.min(), L.d.max())
    G, TG = load_box(); log("box", len(G), "team games", len(TG))
    SP = V.q("SELECT game_date d, player_id::text pid, team_id::text team_id, game_id::text game_id, min_l10, usg_l10, days_rest, tm_vac_min_w, "
             f"coalesce(inj_status_w_tzfix, inj_status_w) inj FROM nba_research.x2_signals_player WHERE game_date<='{END}'")
    SP["pid"] = idnum(SP.pid)
    SG = V.q("SELECT game_date d, game_id::text gid, slate_games, post_allstar, is_playoffs, is_playin, home_team_id::text home_team_id, home_win_pct_std, away_win_pct_std, "
             f"ref_src, crew_pts, crew_pts_vs_lg, crew_fta, crew_fta_vs_lg, crew_pf, crew_pf_vs_lg FROM nba_research.x2_signals_game WHERE game_date<='{END}'")
    SP["game_id"] = SP.game_id.astype(str); SG["gid"] = SG.gid.astype(str)
    SPg = SP.copy()
    # ids read from csv can lose leading zeros: compare numerically
    SPg["game_id"] = idnum(SPg.game_id); SG2 = SG.copy(); SG2["gid"] = idnum(SG2.gid)
    E = eligible(L); log("eligible", len(E))
    save()
    tests = (("T2", lambda: t2(L, E, CAL, G, TG, SG, SPg)), ("T3", lambda: t3(L, E)), ("T4", lambda: t4(L, E)), ("T7", lambda: t7(E, CAL, G, TG, SG)),
             ("T12", lambda: t12(E, CAL, G, SG)), ("T13", lambda: t13_14(L, E, SPg, SG2)), ("T10", lambda: t10(L, SP)))
    only = os.environ.get("ONLY")
    for name, fn in tests:
        if only and name not in only.split(","): continue
        try:
            fn(); log(name, "done", len(OUT))
        except Exception as ex:
            traceback.print_exc(); emit("error", test=name, err=repr(ex)[:300]); log(name, "FAILED", repr(ex)[:300])
        save()
    # Holm and Benjamini-Hochberg across every confirmatory variant, per window
    for w in WINS:
        ps = sorted([(p, n) for n, ww, p in PV if ww == w and p == p])
        m = len(ps); running = 0
        bh = [min(1.0, p * m / (i + 1)) for i, (p, n) in enumerate(ps)]
        for i in range(m - 2, -1, -1): bh[i] = min(bh[i], bh[i + 1])
        for i, (p, n) in enumerate(ps):
            running = max(running, min(1.0, p * (m - i)))
            emit("multiple", window=w, rule=n, p=p, holm=running, bh=bh[i], tests=m)
    save(); log("saved", len(OUT))

if __name__ == "__main__":
    main()
