#!/usr/bin/env python3
"""X2 PROFILE: strictly as-of player profile store + information tests (research only, 2026-12-24).
Writes ONLY nba_research.x2_profile_{player,dict,out}. env STAGE=sample|build|dev|holdout
  sample : build a few dates, no table writes except x2_profile_out
  build  : build the full store, write x2_profile_player / x2_profile_dict, leak audit
  dev    : projection + leg information tests on development/validation only (nothing from 2026-27 outcomes is loaded)
  holdout: 2026-27, once
"""
import io, os, sys, json, time, subprocess, warnings
import numpy as np, pandas as pd
from scipy.special import betainc, gammainc, gammaln
from scipy.optimize import linear_sum_assignment
warnings.filterwarnings("ignore")
STAGE = os.environ.get("STAGE", "sample"); T0 = time.time(); OUT = []
DEV_END, VAL_END, HOLD = "2026-01-31", "2026-06-30", "2026-07-01"
RNG = np.random.default_rng(20261224)
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def emit(sec, rows):
    for r in rows:
        r = {k: (v.item() if isinstance(v, np.generic) else v) for k, v in r.items()}
        r = {k: (None if isinstance(v, float) and not np.isfinite(v) else (round(v, 6) if isinstance(v, float) else v)) for k, v in r.items()}
        OUT.append((STAGE, sec, len(OUT), json.dumps(r, default=str)))
        print("OUT", sec, json.dumps(r, default=str), flush=True)

import psycopg
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout='600s'")
def q(sql):
    b = io.BytesIO()
    with C.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])
def save():
    with C.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_profile_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_profile_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_profile_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
def num(s): return f"regexp_replace({s}::text,'\\D','','g')::bigint"

# ====================================================================== load
def load_raw():
    g = []
    for s in ("", "_postseason"):
        g.append(q(f"""SELECT {num('player_id')} pid, game_id::bigint gid, season, {num('team_id')} tid, game_date d, matchup, min::float8 AS mins, fgm, fga, fg3m, fg3a, ftm, fta,
            oreb, dreb, reb, ast, tov, stl, blk, pf, pfd, pts, plus_minus FROM nba_stats.player_game_log{s} WHERE min>0"""))
    G = pd.concat(g, ignore_index=True).drop_duplicates(["pid", "gid"])
    adv = q(f"SELECT {num('player_id')} pid, game_id::bigint gid, usg_pct, ast_pct, oreb_pct, dreb_pct, reb_pct, ts_pct, efg_pct, pace, off_rating, def_rating FROM nba_stats.player_game_log_advanced").drop_duplicates(["pid", "gid"])
    sco = q(f"SELECT {num('player_id')} pid, game_id::bigint gid, pct_pts_paint, pct_pts_2pt_mr, pct_pts_3pt, pct_pts_ft, pct_pts_fb, pct_ast_fgm, pct_ast_3pm, pct_uast_2pm FROM nba_stats.player_game_log_scoring").drop_duplicates(["pid", "gid"])
    st = pd.concat([q(f"SELECT {num('player_id')} pid, game_id::bigint gid, is_starter FROM nba_stats.player_game_starter_status{s}") for s in ("", "_postseason")]).drop_duplicates(["pid", "gid"])
    per = q(f"""SELECT {num('player_id')} pid, game_id::bigint gid, period, min::float8 qmin, pts qpts, reb qreb, ast qast FROM nba_stats.player_period_log WHERE period<=4
        UNION ALL SELECT {num('player_id')}, game_id::bigint, period, sec/60.0, pts, oreb+dreb, ast FROM nba_research.x2_raw_player_period WHERE period<=4""").drop_duplicates(["pid", "gid", "period"])
    T = pd.concat([q(f"SELECT {num('nba_team_id')} tid, game_id::bigint gid, season, game_date d, plus_minus pm, pts, fga, fta, oreb, tov FROM nba_team.team_game_log{s}") for s in ("", "_postseason")]).drop_duplicates(["tid", "gid"])
    U = q(f"SELECT game_date d, player_id::bigint pid, season, game_id::bigint gid, team_id::bigint tid, opp_team_id::bigint opp, is_home::int AS home, inj_status_w FROM nba_research.x2_signals_player").drop_duplicates(["d", "pid"])
    P = q("SELECT nba_player_id pid, height_inches ht, weight_lbs wt, age, years_pro, draft_year, draft_number, position pos FROM nba_ref.players WHERE nba_player_id IS NOT NULL").drop_duplicates("pid")
    L = q("""SELECT game_date d, player_id::bigint pid, prop, app, line::float8 AS line, stat_actual::float8 AS act FROM nba_research.x2_legs
        WHERE line_type='regular' AND side='O' AND playable AND NOT is_alt AND stat_actual IS NOT NULL AND player_id IS NOT NULL
        AND prop IN ('points','rebounds','assists','pra','threes_made') AND app IN ('prizepicks','underdog','betr','sleeper','fliff')""")
    for f in (G, T, U, L): f["d"] = pd.to_datetime(f["d"])
    for c in ("mins", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "tov", "stl", "blk", "pf", "pfd", "pts", "plus_minus"): G[c] = G[c].astype(float)
    qp = per.pivot_table(index=["pid", "gid"], columns="period", values=["qmin", "qpts", "qreb", "qast"], aggfunc="sum")
    qp.columns = [f"{a}{int(b)}" for a, b in qp.columns]; qp = qp.reset_index()
    for f in (adv, sco, st, qp): G = G.merge(f, on=["pid", "gid"], how="left")
    G = G.sort_values(["pid", "d", "gid"], kind="stable").reset_index(drop=True)
    log("loaded", len(G), "games", len(T), "team games", len(U), "universe", len(L), "line rows")
    return dict(G=G, T=T.sort_values(["tid", "d"]).reset_index(drop=True), U=U, P=P, L=L)

# ====================================================================== window helpers
def win_index(keys, W):
    """for row k the positions of the last W rows (incl k) of the same key; -1 = none. keys must be sorted."""
    n = len(keys); first = np.r_[True, keys[1:] != keys[:-1]]; start = np.maximum.accumulate(np.where(first, np.arange(n), 0))
    I = np.arange(n)[:, None] - np.arange(W - 1, -1, -1)[None, :]
    return np.where(I >= start[:, None], I, -1)
def take(v, I):
    v = np.asarray(v, np.float32); M = v[np.maximum(I, 0)]; M[I < 0] = np.nan; return M
nm = lambda M: np.nanmean(M, 1)
ns = lambda M: np.nanstd(M, 1)
def share(cond, M):
    ok = np.isfinite(M); return np.where(ok.sum(1) > 0, (cond & ok).sum(1) / np.maximum(ok.sum(1), 1), np.nan)
def quant(M, p):
    S = np.sort(M, 1); c = np.isfinite(M).sum(1); pos = np.maximum(c - 1, 0) * p; lo = pos.astype(int); hi = np.minimum(lo + 1, np.maximum(c - 1, 0)); r = np.arange(len(M))
    return np.where(c > 0, S[r, lo] + (S[r, hi] - S[r, lo]) * (pos - lo), np.nan)
def ratio(a, b): return np.where(np.abs(b) > 1e-9, a / np.where(b == 0, 1, b), np.nan)
def nsum(M): return np.nansum(M, 1)
def corr(A, B):
    ok = np.isfinite(A) & np.isfinite(B); n = ok.sum(1); A = np.where(ok, A, 0); B = np.where(ok, B, 0)
    ma = A.sum(1) / np.maximum(n, 1); mb = B.sum(1) / np.maximum(n, 1)
    A = np.where(ok, A - ma[:, None], 0); B = np.where(ok, B - mb[:, None], 0)
    return np.where(n >= 15, ratio((A * B).sum(1), np.sqrt((A * A).sum(1) * (B * B).sum(1))), np.nan)

STATS = ["pts", "reb", "ast", "fg3m", "pra", "stl", "blk", "tov"]
DICT = {}
def add(F, name, v, block, desc, window="last 40 games", src="nba_stats.player_game_log"):
    F[name] = np.asarray(v, float); DICT[name] = (block, desc, window, src)

def team_context(D):
    """per team game: margin, b2b, and season-to-date def/pace/size BEFORE that game with league tercile."""
    T = D["T"].copy(); G = D["G"]; P = D["P"]
    T["poss"] = T.fga + .44 * T.fta - T.oreb + T.tov; T["allow"] = T.pts - T.pm
    T["b2b"] = (T.groupby("tid").d.diff().dt.days == 1).astype(float)
    g = G[["tid", "gid", "d", "pid", "mins"]].merge(P[["pid", "ht"]], on="pid", how="left")
    g["mh"] = g.mins * g.ht; a = g[g.ht.notna()].groupby(["tid", "gid"])[["mh", "mins"]].sum(); T = T.join((a.mh / a.mins).rename("hgt"), on=["tid", "gid"])
    gr = T.groupby(["tid", "season"])
    for c, src in (("defr", None), ("pace", "poss"), ("size", "hgt")):
        if src is None:
            num_ = gr.allow.cumsum() - T.allow; den = gr.poss.cumsum() - T.poss; T[c] = 100 * num_ / den.where(den > 0)
        else:
            cs = gr[src].cumsum() - T[src].fillna(0); cn = gr.cumcount(); T[c] = cs / cn.where(cn >= 5)
        # tercile against the other teams' latest value on earlier dates
        T = T.sort_values("d"); piv = T.pivot_table(index="d", columns="tid", values=c, aggfunc="last").ffill()
        lo = piv.quantile(1 / 3, axis=1); hi = piv.quantile(2 / 3, axis=1)
        T[c + "_t"] = np.where(T[c].isna(), np.nan, (T[c] > T.d.map(lo)).astype(float) + (T[c] > T.d.map(hi)).astype(float))
        T = T.sort_values(["tid", "d"])
        gr = T.groupby(["tid", "season"])
    return T.reset_index(drop=True)

def build_states(D):
    """state AFTER each player game (includes that game). A row for date d takes the last state with game date < d."""
    G = D["G"]; T = team_context(D)
    G = G.merge(T[["tid", "gid", "pm", "b2b", "defr_t", "pace_t", "size_t"]].rename(columns=dict(pm="tm")), on=["tid", "gid"], how="left")
    keys = G.pid.values; I40 = win_index(keys, 40); I20 = I40[:, -20:]; I10 = I40[:, -10:]; I5 = I40[:, -5:]; I80 = win_index(keys, 80)
    F = {}
    V = {c: G[c].values.astype(float) for c in ["mins", "fgm", "fga", "fg3m", "fg3a", "ftm", "fta", "oreb", "dreb", "reb", "ast", "tov", "stl", "blk", "pf", "pfd", "pts", "tm", "b2b", "is_starter", "usg_pct", "ast_pct", "oreb_pct", "dreb_pct", "reb_pct", "ts_pct", "efg_pct", "pace", "off_rating", "def_rating",
        "pct_pts_paint", "pct_pts_2pt_mr", "pct_pts_3pt", "pct_pts_ft", "pct_pts_fb", "pct_ast_fgm", "pct_ast_3pm", "pct_uast_2pm"]}
    V["pra"] = V["pts"] + V["reb"] + V["ast"]; V["fg2a"] = V["fga"] - V["fg3a"]
    M40 = {c: take(V[c], I40) for c in V}
    mn = M40["mins"]; smin = nsum(mn); n40 = np.isfinite(mn).sum(1)
    add(F, "n_games40", n40, "context", "games available in the 40-game window")
    add(F, "games_career", pd.Series(keys).groupby(keys).cumcount().values + 1, "context", "games since 2023-24", "all")
    # ---- role
    for c, lab in (("usg_pct", "usage"), ("ast_pct", "assist pct"), ("oreb_pct", "off reb pct"), ("dreb_pct", "def reb pct"), ("reb_pct", "reb pct"), ("ts_pct", "true shooting"), ("efg_pct", "efg"), ("pace", "on-court pace"), ("off_rating", "off rating"), ("def_rating", "def rating"),
                   ("pct_pts_paint", "share pts paint"), ("pct_pts_2pt_mr", "share pts midrange"), ("pct_pts_3pt", "share pts 3pt"), ("pct_pts_ft", "share pts ft"), ("pct_pts_fb", "share pts fastbreak"), ("pct_ast_fgm", "share of makes assisted"), ("pct_ast_3pm", "share of 3s assisted"), ("pct_uast_2pm", "share of 2s unassisted")):
        add(F, "role_" + c, np.nansum(M40[c] * mn, 1) / np.where(np.nansum(np.where(np.isfinite(M40[c]), mn, 0), 1) > 0, np.nansum(np.where(np.isfinite(M40[c]), mn, 0), 1), np.nan), "role", lab + " (minute weighted)", src="player_game_log_advanced/_scoring")
    add(F, "role_usg_sd", ns(M40["usg_pct"]), "role", "sd of usage")
    add(F, "role_3pa_share", ratio(nsum(M40["fg3a"]), nsum(M40["fga"])), "role", "3PA / FGA")
    add(F, "role_fta_rate", ratio(nsum(M40["fta"]), nsum(M40["fga"])), "role", "FTA / FGA")
    add(F, "role_ast_tov", ratio(nsum(M40["ast"]), nsum(M40["tov"]) + 1), "role", "assists / (turnovers+1)")
    for c in ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fga", "fg3a", "fta", "pf", "pfd", "oreb", "dreb", "fg2a"):
        add(F, f"r36_{c}", 36 * ratio(nsum(M40[c]), smin), "role", f"{c} per 36 minutes")
    add(F, "role_starter_share", nm(M40["is_starter"]), "role", "share of games started", src="player_game_starter_status")
    # ---- minutes stability
    mm = nm(mn); med = quant(mn, .5); msd = ns(mn)
    add(F, "min_mean40", mm, "minutes", "mean minutes"); add(F, "min_med40", med, "minutes", "median minutes"); add(F, "min_sd40", msd, "minutes", "sd of minutes"); add(F, "min_cv40", ratio(msd, mm), "minutes", "cv of minutes")
    add(F, "min_iqr40", quant(mn, .75) - quant(mn, .25), "minutes", "IQR of minutes"); add(F, "min_q10_40", quant(mn, .1), "minutes", "10th pct minutes"); add(F, "min_q90_40", quant(mn, .9), "minutes", "90th pct minutes")
    prior10 = pd.Series(V["mins"]).groupby(keys).transform(lambda s: s.shift().rolling(10, min_periods=3).mean()).values
    priormed = pd.Series(V["mins"]).groupby(keys).transform(lambda s: s.shift().rolling(20, min_periods=5).median()).values
    dev = take(V["mins"] - prior10, I40)
    add(F, "min_within4_exp", share(np.abs(dev) <= 4, dev), "minutes", "share of games within 4 of the prior-10 expectation")
    add(F, "min_miss_low", share(dev <= -6, dev), "minutes", "share of games 6+ below expectation"); add(F, "min_miss_high", share(dev >= 6, dev), "minutes", "share 6+ above expectation")
    add(F, "min_within4_med", share(np.abs(mn - med[:, None]) <= 4, mn), "minutes", "share within 4 of window median")
    add(F, "min_share_lt15", share(mn < 15, mn), "minutes", "share of games under 15 minutes"); add(F, "min_share_gt34", share(mn > 34, mn), "minutes", "share over 34 minutes")
    ft = take((V["pf"] >= 5).astype(float), I40); add(F, "foul_trouble40", nm(ft), "minutes", "share of games with 5+ fouls")
    fts = take(((V["pf"] >= 4) & (V["mins"] < priormed - 4)).astype(float), I40); add(F, "foul_short40", nm(fts), "minutes", "4+ fouls and 4+ min under median")
    ee = take(((V["mins"] < .5 * priormed) & (priormed >= 20)).astype(float), I40); add(F, "early_exit40", nm(ee), "minutes", "share with under half own median minutes (median>=20): injury/ejection exits")
    am = np.abs(M40["tm"]); blow = am >= 15; close = am <= 7
    def cond_mean(M, c): return np.where((c & np.isfinite(M)).sum(1) >= 3, np.nanmean(np.where(c, M, np.nan), 1), np.nan)
    nb = (blow & np.isfinite(mn)).sum(1); nc = (close & np.isfinite(mn)).sum(1)
    bd = np.nan_to_num(cond_mean(mn, blow) - cond_mean(mn, close)) * np.minimum(nb, nc) / (np.minimum(nb, nc) + 8)
    add(F, "min_blow_minus_close", bd, "minutes", "minutes in 15+ margin games minus 7- margin games, shrunk n/(n+8) (garbage-time dependence)", src="team_game_log")
    add(F, "min_corr_absmargin", corr(mn, am), "minutes", "correlation of minutes with |margin|")
    add(F, "min_corr_margin", corr(mn, M40["tm"]), "minutes", "correlation of minutes with signed margin")
    b = M40["b2b"]; nbb = ((b == 1) & np.isfinite(mn)).sum(1)
    add(F, "min_b2b_delta", np.nan_to_num(np.where((b == 1).sum(1) >= 1, np.nanmean(np.where(b == 1, mn, np.nan), 1), np.nan) - np.nanmean(np.where(b == 0, mn, np.nan), 1)) * nbb / (nbb + 8), "minutes", "minutes on 2nd night of b2b minus others, shrunk")
    add(F, "min_trend_5_40", nm(M40["mins"][:, -5:]) - mm, "minutes", "last-5 minus 40-game minutes")
    add(F, "start_changes20", np.nansum(np.abs(np.diff(take(V["is_starter"], I20), axis=1)), 1), "minutes", "starter/bench switches in last 20")
    # ---- shape and consistency per stat
    for s in STATS:
        x = M40[s]; m = nm(x); sd = ns(x); md = quant(x, .5); md1 = np.maximum(md, .5)
        add(F, f"{s}_mean40", m, "shape", f"{s} mean")
        add(F, f"{s}_cv", ratio(sd, m), "shape", f"{s} coefficient of variation")
        add(F, f"{s}_skew", ratio(np.nanmean((x - m[:, None]) ** 3, 1), sd ** 3), "shape", f"{s} skew")
        add(F, f"{s}_zero", share(x == 0, x), "shape", f"{s} share of zero games")
        add(F, f"{s}_boom", share(x > 1.2 * md[:, None], x), "shape", f"{s} share above 1.2x own median")
        add(F, f"{s}_bust", share(x < .8 * md[:, None], x), "shape", f"{s} share below 0.8x own median")
        add(F, f"{s}_boombust", F[f"{s}_boom"] + F[f"{s}_bust"], "shape", f"{s} boom+bust index")
        add(F, f"{s}_floor", quant(x, .2) / md1, "shape", f"{s} 20th pct / median"); add(F, f"{s}_ceil", quant(x, .85) / md1, "shape", f"{s} 85th pct / median")
        add(F, f"{s}_meanmed", (m - md) / np.maximum(sd, .5), "shape", f"{s} (mean-median)/sd")
        rmed = pd.Series(V[s]).groupby(keys).transform(lambda z: z.shift().rolling(20, min_periods=8).median()).values
        hit = np.where(np.isfinite(rmed) & (V[s] != rmed), (V[s] > rmed).astype(float), np.nan); H = take(hit, I20)
        add(F, f"{s}_ovmed20", nm(H), "consistency", f"{s}: share over own prior rolling median (pushes out)", "last 20 games")
        long_ = pd.Series(V[s]).groupby(keys).transform(lambda z: z.shift().rolling(40, min_periods=10).mean()).values
        l5p = pd.Series(V[s]).groupby(keys).transform(lambda z: z.shift().rolling(5, min_periods=5).mean()).values
        res = take(V[s] - long_, I40); lag = np.concatenate([np.full((len(res), 1), np.nan), res[:, :-1]], 1)
        add(F, f"{s}_ac1", corr(res, lag), "consistency", f"{s}: lag-1 autocorrelation of deviations from long mean (streakiness)")
        add(F, f"{s}_formpred", corr(take(l5p - long_, I40), res), "consistency", f"{s}: correlation of (last5-long) with next-game deviation (is form predictive)")
        add(F, f"{s}_form5z", (nm(x[:, -5:]) - m) / np.maximum(sd, .5), "consistency", f"{s}: last-5 minus 40-game mean in sd units")
    # ---- shot profile
    for a, mk, lab in (("fga", "fgm", "fg"), ("fg3a", "fg3m", "fg3"), ("fta", "ftm", "ft")):
        long_pct = ratio(nsum(take(V[mk], I80)), nsum(take(V[a], I80))); s10 = ratio(nsum(take(V[mk], I10)), nsum(take(V[a], I10)))
        add(F, f"shot_{lab}_pct80", long_pct, "shot", f"{lab}% long run", "last 80 games")
        add(F, f"shot_{lab}_luck10", s10 - long_pct, "shot", f"{lab}% last 10 minus long run (regression signal)")
        add(F, f"shot_{a}_cv", ratio(ns(M40[a]), nm(M40[a])), "shot", f"{a} volume cv"); add(F, f"shot_{a}_trend", ratio(nm(take(V[a], I5)), nm(M40[a])), "shot", f"{a} last-5 / 40-game volume")
    p3 = F["shot_fg3_pct80"]; p2 = ratio(nsum(take(V["fgm"] - V["fg3m"], I80)), nsum(take(V["fg2a"], I80))); pf_ = F["shot_ft_pct80"]
    exp_pts = 2 * np.nan_to_num(p2) * nm(take(V["fg2a"], I10)) + 3 * np.nan_to_num(p3) * nm(take(V["fg3a"], I10)) + np.nan_to_num(pf_) * nm(take(V["fta"], I10))
    add(F, "shot_pts_luck10", nm(take(V["pts"], I10)) - exp_pts, "shot", "last-10 points minus points expected from last-10 volume at long-run percentages")
    add(F, "shot_make_sd", ns(np.where(M40["fga"] >= 3, M40["efg_pct"], np.nan)), "shot", "sd of game eFG (3+ FGA)")
    # ---- rebound / assist profile
    add(F, "reb_oreb_share", ratio(nsum(M40["oreb"]), nsum(M40["reb"])), "rebast", "offensive share of rebounds")
    # ---- quarter profile
    Q = {c: take(G[c].values if c in G else np.full(len(G), np.nan), I40) for c in [f"{a}{p}" for a in ("qmin", "qpts", "qreb", "qast") for p in (1, 2, 3, 4)]}
    hasq = np.isfinite(Q["qmin1"]) | np.isfinite(Q["qmin4"]) | np.isfinite(Q["qmin2"])
    for a, lab in (("qmin", "minutes"), ("qpts", "points"), ("qreb", "rebounds"), ("qast", "assists")):
        tot = sum(np.nansum(np.where(hasq, np.nan_to_num(Q[f"{a}{p}"]), 0), 1) for p in (1, 2, 3, 4))
        for p in (1, 4): add(F, f"q{p}_share_{a[1:]}", ratio(np.nansum(np.where(hasq, np.nan_to_num(Q[f'{a}{p}']), 0), 1), tot), "quarter", f"Q{p} share of {lab}", src="player_period_log + x2_raw_player_period")
        add(F, f"h1_share_{a[1:]}", ratio(sum(np.nansum(np.where(hasq, np.nan_to_num(Q[f'{a}{p}']), 0), 1) for p in (1, 2)), tot), "quarter", f"1st half share of {lab}", src="player_period_log")
    q4 = np.where(hasq, np.nan_to_num(Q["qmin4"]), np.nan); q1 = np.where(hasq, np.nan_to_num(Q["qmin1"]), np.nan)
    add(F, "q1_min_mean", nm(q1), "quarter", "mean Q1 minutes"); add(F, "q4_min_mean", nm(q4), "quarter", "mean Q4 minutes"); add(F, "q4_min_sd", ns(q4), "quarter", "sd Q4 minutes")
    add(F, "q4_sit_rate", share(q4 < .5, q4), "quarter", "share of games not playing in Q4")
    add(F, "q4_close_min", cond_mean(q4, am <= 8), "quarter", "Q4 minutes in close games (closer)"); add(F, "q4_blow_min", cond_mean(q4, am >= 15), "quarter", "Q4 minutes in blowouts")
    # ---- splits (own history, shrunk) and opponent type
    M80 = {c: take(V[c], I80) for c in ["mins", "pts", "reb", "ast"]}
    home = (~G.matchup.astype(str).str.contains("@")).values.astype(float)
    rest = G.groupby("pid").d.diff().dt.days.values.astype(float)
    def split(name, ind, block, desc):
        ind_ = take(ind, I80); a = ind_ == 1; o = ind_ == 0; na = a.sum(1); no = o.sum(1); w = np.minimum(na, no); w = w / (w + 25)
        for s in ("pts", "reb", "ast"):
            r = M80[s]; mi = M80["mins"]
            d_ = 36 * (ratio(np.nansum(np.where(a, r, 0), 1), np.nansum(np.where(a, mi, 0), 1)) - ratio(np.nansum(np.where(o, r, 0), 1), np.nansum(np.where(o, mi, 0), 1)))
            add(F, f"{name}_{s}36", np.nan_to_num(d_) * w, block, f"{desc}: {s} per 36 difference, shrunk", "last 80 games")
        d_ = np.nan_to_num(np.nanmean(np.where(a, M80["mins"], np.nan), 1) - np.nanmean(np.where(o, M80["mins"], np.nan), 1))
        add(F, f"{name}_min", d_ * w, block, f"{desc}: minutes difference, shrunk", "last 80 games")
    split("home", home, "splits", "home minus away")
    split("rest2", np.where(np.isfinite(rest), (rest >= 2).astype(float), np.nan), "splits", "2+ days rest minus b2b")
    for c, lab in (("pace_t", "fast opponents"), ("defr_t", "weak defences"), ("size_t", "big opponents")):
        t = G[c].values.astype(float)
        split("vs_hi_" + c[:-2], np.where(t == 2, 1., np.where(t == 0, 0., np.nan)), "opptype", lab + " minus opposite tercile")
    # stability of the home split: same sign in both halves of the window
    for s in ("pts",):
        def hd(sl):
            a = take(home, I80)[:, sl] == 1; o = take(home, I80)[:, sl] == 0
            return np.nanmean(np.where(a, M80[s][:, sl], np.nan), 1) - np.nanmean(np.where(o, M80[s][:, sl], np.nan), 1)
        add(F, "home_pts_stable", np.nan_to_num(np.sign(hd(slice(0, 40))) * (np.sign(hd(slice(0, 40))) == np.sign(hd(slice(40, 80))))), "splits", "sign of home split when both 40-game halves agree, else 0", "last 80 games")
    # ---- simple projection pieces
    pos = D["P"].set_index("pid").pos.astype(str).str[:1]; posv = pd.Series(keys).map(pos).fillna("F").values
    F["ew_min"] = pd.Series(V["mins"]).groupby(keys).transform(lambda z: z.ewm(halflife=3).mean()).values
    emin = pd.Series(V["mins"]).groupby(keys).transform(lambda z: z.ewm(halflife=15).sum()).values
    prior_mask = (G.d < "2024-10-01").values
    for s in STATS:
        es = pd.Series(V[s]).groupby(keys).transform(lambda z: z.ewm(halflife=15).sum()).values
        pr = {p: V[s][prior_mask & (posv == p)].sum() / max(V["mins"][prior_mask & (posv == p)].sum(), 1) for p in np.unique(posv)}
        prv = pd.Series(posv).map(pr).values.astype(float)
        F["rate_" + s] = (es + 120 * prv) / (emin + 120)
        for w, I_ in ((5, I5), (10, I10)): F[f"m{w}_{s}"] = nm(take(V[s], I_))
    F["m10_min"] = nm(take(V["mins"], I10))
    S = pd.DataFrame(F); S.insert(0, "pid", keys); S.insert(1, "d_last", G.d.values); S["tid_last"] = G.tid.values; S["season_last"] = G.season.astype(str).values
    return S, T

# ====================================================================== teammates (with / without)
def key_teammates(D):
    """per (team, season) game: the key big / creator / scorer judged from games before it, their presence, and the ids after the game."""
    G = D["G"][["tid", "gid", "d", "season", "pid", "mins", "reb_pct", "ast_pct", "usg_pct"]]
    pres, after = [], []
    for (tid, season), g in G.groupby(["tid", "season"], sort=False):
        acc = {}
        for (d, gid), gm in g.groupby(["d", "gid"], sort=True):
            def keys_now():
                out = {}
                el = [(p, a) for p, a in acc.items() if a[0] >= 5 and a[1] / a[0] >= 18]
                for j, lab in ((2, "big"), (3, "cre"), (4, "sco")):
                    out[lab] = max(el, key=lambda t: (t[1][j] / t[1][0], t[0]))[0] if el else -1
                return out
            k = keys_now(); here = set(gm.pid.values)
            pres.append((tid, gid, k["big"], int(k["big"] in here), k["cre"], int(k["cre"] in here), k["sco"], int(k["sco"] in here)))
            for p, m, r, a_, u in gm[["pid", "mins", "reb_pct", "ast_pct", "usg_pct"]].values:
                p = int(p); a = acc.setdefault(p, [0, 0., 0., 0., 0.]); a[0] += 1; a[1] += m
                a[2] += 0 if r != r else r; a[3] += 0 if a_ != a_ else a_; a[4] += 0 if u != u else u
            k = keys_now(); after.append((tid, season, d, k["big"], k["cre"], k["sco"]))
    P = pd.DataFrame(pres, columns=["tid", "gid", "big", "big_in", "cre", "cre_in", "sco", "sco_in"])
    A = pd.DataFrame(after, columns=["tid", "season", "d_t", "big", "cre", "sco"]).sort_values("d_t")
    return P, A

def teammate_states(D):
    P, A = key_teammates(D)
    G = D["G"][["pid", "tid", "gid", "d", "mins", "reb", "ast", "pts", "usg_pct"]].merge(P, on=["tid", "gid"], how="left")
    keys = G.pid.values; I = win_index(keys, 60); F = {}
    mi = take(G.mins, I)
    for lab, desc in (("big", "key big"), ("cre", "key creator"), ("sco", "top-usage teammate")):
        self_ = (G[lab].values == keys) | (G[lab].values < 0)
        ind = np.where(self_, np.nan, G[lab + "_in"].values.astype(float)); Z = take(ind, I)
        a = Z == 1; o = Z == 0; no = o.sum(1); na = a.sum(1); w = np.minimum(na, no); w = w / (w + 10)
        for s in ("reb", "ast", "pts"):
            x = take(G[s], I)
            d_ = 36 * (ratio(np.nansum(np.where(o, x, 0), 1), np.nansum(np.where(o, mi, 0), 1)) - ratio(np.nansum(np.where(a, x, 0), 1), np.nansum(np.where(a, mi, 0), 1)))
            add(F, f"wo_{lab}_{s}36", np.nan_to_num(d_) * w, "teammate", f"{s} per 36 without {desc} minus with him, shrunk n/(n+10)", "last 60 games")
        d_ = np.nan_to_num(np.nanmean(np.where(o, mi, np.nan), 1) - np.nanmean(np.where(a, mi, np.nan), 1))
        add(F, f"wo_{lab}_min", d_ * w, "teammate", f"minutes without {desc} minus with, shrunk", "last 60 games")
        add(F, f"wo_{lab}_n", np.where(o.sum(1) > 0, no, 0), "teammate", f"games without {desc} in window", "last 60 games")
    S = pd.DataFrame(F); S.insert(0, "pid", keys); S.insert(1, "d_last", G.d.values)
    return S, A

# ====================================================================== line-relative history (priced games before d)
def line_states(D):
    L = D["L"].copy(); G = D["G"]
    pri = dict(prizepicks=0, underdog=1, betr=2, sleeper=3, fliff=4); L["pri"] = L.app.map(pri)
    C_ = L.sort_values(["pid", "d", "prop", "pri", "line"]).drop_duplicates(["pid", "d", "prop"]).copy()
    C_["res"] = (C_.act - C_.line) / np.sqrt(C_.line + 1)
    C_["ov"] = np.where(C_.act == C_.line, np.nan, (C_.act > C_.line).astype(float))
    # rolling median of the player's own stat before the priced date
    col = dict(points="pts", rebounds="reb", assists="ast", threes_made="fg3m", pra="pra")
    Gm = G[["pid", "d", "pts", "reb", "ast", "fg3m"]].copy(); Gm["pra"] = Gm.pts + Gm.reb + Gm.ast
    out = []
    for p, s in col.items():
        med = Gm[["pid", "d", s]].copy(); med["med"] = med.groupby("pid")[s].transform(lambda z: z.rolling(20, min_periods=8).median())
        a = C_[C_["prop"] == p].sort_values("d")
        out.append(pd.merge_asof(a, med[["pid", "d", "med"]].dropna().sort_values("d"), on="d", by="pid", allow_exact_matches=False))
    C_ = pd.concat(out).sort_values(["pid", "d", "prop"]).reset_index(drop=True)
    C_["respect"] = (C_.line - C_.med) / np.sqrt(C_.line + 1)
    gp = C_.groupby(["pid", "prop"], sort=False)
    C_["dline"] = (C_.line - gp.line.shift()) / np.sqrt(C_.line + 1); C_["pres"] = gp.res.shift()
    frames = []
    def states(a, label, desc, wins):
        a = a.sort_values(["pid", "d", "prop"]).reset_index(drop=True); keys = a.pid.values; F = {}
        for w, size in wins:
            I = win_index(keys, size)
            add(F, f"ln_{label}_ov{w}", nm(take(a.ov, I)), "line", f"{desc}: share over the posted line, last {w} priced games", f"last {w}", "x2_legs regular lines (earlier dates)")
        I = win_index(keys, size)
        add(F, f"ln_{label}_res", nm(take(a.res, I)), "line", f"{desc}: mean (actual-line)/sqrt(line+1)", f"last {w}", "x2_legs")
        add(F, f"ln_{label}_ressd", ns(take(a.res, I)), "line", f"{desc}: sd of that", f"last {w}", "x2_legs")
        add(F, f"ln_{label}_respect", nm(take(a.respect, I)), "line", f"{desc}: mean (line - own rolling median)/sqrt(line+1)", f"last {w}", "x2_legs + game log")
        add(F, f"ln_{label}_n", np.isfinite(take(a.ov, I)).sum(1), "line", f"{desc}: priced rows in window", f"last {w}", "x2_legs")
        X = take(a.pres, I); Y = take(a.dline, I)
        add(F, f"ln_{label}_react", corr(X, Y), "line", f"{desc}: correlation of line change with previous result vs line (how the line reacts)", f"last {w}", "x2_legs")
        big = X > .8; add(F, f"ln_{label}_afterbig", np.where((big & np.isfinite(take(a.ov, I))).sum(1) >= 3, np.nanmean(np.where(big, take(a.ov, I), np.nan), 1), np.nan), "line", f"{desc}: over rate in the game after beating the line by a lot", f"last {w}", "x2_legs")
        S = pd.DataFrame(F); S.insert(0, "pid", keys); S.insert(1, "d_last", a.d.values)
        return S.drop_duplicates(["pid", "d_last"], keep="last")
    frames.append(states(C_, "all", "all 5 core props", ((10, 30), (20, 60), (40, 120))))
    for p, s in col.items(): frames.append(states(C_[C_["prop"] == p], s, p, ((10, 10), (20, 20), (40, 40))))
    for app in ("prizepicks", "underdog", "betr"):
        a = L[L.app == app].sort_values(["pid", "d", "prop", "line"]).drop_duplicates(["pid", "d", "prop"]).copy()
        a["ov"] = np.where(a.act == a.line, np.nan, (a.act > a.line).astype(float))
        a = a.sort_values(["pid", "d", "prop"]).reset_index(drop=True); F = {}
        add(F, f"ln_{app}_ov20", nm(take(a.ov, win_index(a.pid.values, 100))), "line", f"{app}: share over its lines, last ~20 priced games (100 rows)", "100 rows", "x2_legs")
        S = pd.DataFrame(F); S.insert(0, "pid", a.pid.values); S.insert(1, "d_last", a.d.values); frames.append(S.drop_duplicates(["pid", "d_last"], keep="last"))
    # previous posted line and previous actual per prop (for 'line follows a spike')
    for p, s in col.items():
        a = C_[C_["prop"] == p][["pid", "d", "line", "act"]].rename(columns=dict(d="d_last", line=f"ln_{s}_prevline", act=f"ln_{s}_prevact"))
        for c in (f"ln_{s}_prevline", f"ln_{s}_prevact"): DICT[c] = ("line", f"previous priced {p} game: " + c.split("_")[-1], "last 1", "x2_legs")
        frames.append(a)
    return frames

ROLEVEC = ["role_usg_pct", "role_ast_pct", "role_oreb_pct", "role_dreb_pct", "role_3pa_share", "role_fta_rate", "role_pct_pts_paint", "role_pct_pts_2pt_mr", "role_pct_ast_fgm", "min_mean40", "r36_blk", "r36_stl", "ht"]
REFITS = ["2024-10-01", "2025-02-01", "2025-10-01", "2026-02-01", "2026-10-01", "2026-12-01"]; K = 8
def kmeans(X, k, seed=7, init=None):
    rng = np.random.default_rng(seed); best = None
    for rep in range(1 if init is not None else 8):
        if init is not None: c = init.copy()
        else:
            c = X[[rng.integers(len(X))]]
            for _ in range(k - 1):
                dd = ((X[:, None, :] - c[None]) ** 2).sum(2).min(1); c = np.vstack([c, X[rng.choice(len(X), p=dd / dd.sum())]])
        for _ in range(60):
            dd = ((X[:, None, :] - c[None]) ** 2).sum(2); a = dd.argmin(1)
            c2 = np.array([X[a == j].mean(0) if (a == j).any() else c[j] for j in range(k)])
            if np.allclose(c, c2): break
            c = c2
        inert = ((X - c[a]) ** 2).sum()
        if best is None or inert < best[0]: best = (inert, c)
    return best[1]

def archetypes(R, S, P):
    prevc = None; scaler = None; cents = {}; desc = []
    Sx = S[["pid", "d_last"] + [c for c in ROLEVEC if c != "ht"] + ["n_games40"]]
    ht = P[["pid", "ht"]]
    for rf in REFITS:
        snap = Sx[(Sx.d_last < rf) & (Sx.d_last >= pd.Timestamp(rf) - pd.Timedelta(days=270))].groupby("pid").tail(1)
        snap = snap[snap.n_games40 >= 20].merge(ht, on="pid", how="left").sort_values("pid")
        if len(snap) < 100: continue
        X = snap[ROLEVEC].values.astype(float)
        if scaler is None: scaler = (np.nanmean(X, 0), np.nanstd(X, 0) + 1e-9)
        Z = np.nan_to_num((X - scaler[0]) / scaler[1])
        c = kmeans(Z, K, init=prevc)
        if prevc is not None:
            cost = ((prevc[:, None, :] - c[None]) ** 2).sum(2); _, col = linear_sum_assignment(cost); c = c[col]
        prevc = c; cents[rf] = c
        a = ((Z[:, None, :] - c[None]) ** 2).sum(2).argmin(1)
        for j in range(K):
            raw = c[j] * scaler[1] + scaler[0]
            desc.append(dict(refit=rf, arch=j, n=int((a == j).sum()), **{v: round(float(raw[i]), 3) for i, v in enumerate(ROLEVEC)}))
    Z = np.nan_to_num((R[ROLEVEC].values.astype(float) - scaler[0]) / scaler[1])
    ds = np.full((len(R), K), np.nan); d = R.d.values
    for i, rf in enumerate(sorted(cents)):
        nxt = sorted(cents)[i + 1] if i + 1 < len(cents) else "2100-01-01"
        s = (d >= np.datetime64(rf)) & (d < np.datetime64(nxt))
        ds[s] = np.sqrt(((Z[s][:, None, :] - cents[rf][None]) ** 2).sum(2))
    valid = np.isfinite(ds[:, 0]) & (R.n_games40.values >= 10)
    F = {}
    add(F, "arch_id", np.where(valid, np.argmin(np.nan_to_num(ds, nan=1e9), 1), np.nan), "role", "role archetype 0-7 (k-means on 13 role features, refit on earlier data only, ids matched across refits)", "refit dates", "derived")
    for j in range(K): add(F, f"arch_d{j}", np.where(valid, ds[:, j], np.nan), "role", f"distance to archetype {j} centroid", "refit dates", "derived")
    add(F, "arch_margin", np.where(valid, np.sort(np.nan_to_num(ds, nan=1e9), 1)[:, 1] - np.min(np.nan_to_num(ds, nan=1e9), 1), np.nan), "role", "how clearly the player fits one archetype", "refit dates", "derived")
    return pd.concat([R.reset_index(drop=True), pd.DataFrame(F)], axis=1), desc

def build(D, dates=None):
    S, T = build_states(D); TM, A = teammate_states(D); LS = line_states(D)
    U = D["U"] if dates is None else D["U"][D["U"].d.isin(dates)]
    R = U.sort_values(["d", "pid"]).reset_index(drop=True)
    R = pd.merge_asof(R, S.sort_values("d_last"), left_on="d", right_on="d_last", by="pid", allow_exact_matches=False)
    R = pd.merge_asof(R.sort_values("d"), TM.sort_values("d_last").rename(columns=dict(d_last="d_tm")), left_on="d", right_on="d_tm", by="pid", allow_exact_matches=False)
    for fr in LS:
        x = fr.sort_values("d_last").rename(columns=dict(d_last="d_ln"))
        R = pd.merge_asof(R.sort_values("d"), x, left_on="d", right_on="d_ln", by="pid", allow_exact_matches=False).drop(columns="d_ln")
    # today's key teammates and their report status
    R = pd.merge_asof(R.sort_values("d"), A.rename(columns=dict(big="kbig", cre="kcre", sco="ksco", season="season_t")), left_on="d", right_on="d_t", by="tid", allow_exact_matches=False)
    inj = D["U"][["d", "pid", "inj_status_w"]]; out = inj[inj.inj_status_w.isin(["Out", "Doubtful"])]
    okey = set(zip(out.d.values.astype("datetime64[D]").astype(int), out.pid.values))
    dd = R.d.values.astype("datetime64[D]").astype(int)
    F = {}
    for lab, col, desc in (("big", "kbig", "key big"), ("cre", "kcre", "key creator"), ("sco", "ksco", "top-usage teammate")):
        k = R[col].fillna(-1).astype(np.int64).values
        o = np.array([(a, b) in okey for a, b in zip(dd, k)]) & (k != R.pid.values)
        add(F, f"tm_{lab}_out", o, "teammate", f"{desc} listed Out/Doubtful in the last report at board time", "today", "x2_signals_player.inj_status_w")
        for s in ("reb", "ast", "pts", "min"):
            nmx = f"wo_{lab}_{s}36" if s != "min" else f"wo_{lab}_min"
            add(F, f"tm_{lab}_out_x_{s}", o * np.nan_to_num(R[nmx].values), "teammate", f"{desc} out x own {s} without-him effect", "today", "derived")
    R = pd.concat([R.reset_index(drop=True), pd.DataFrame(F)], axis=1)
    # row-level context
    P = D["P"]; R = R.merge(P[["pid", "ht", "wt", "age", "years_pro", "draft_year", "draft_number", "pos"]], on="pid", how="left")
    sy = R.season.astype(str).str[:4].astype(int)
    F = {}
    add(F, "bio_height", R.ht, "role", "height inches", "static", "nba_ref.players"); add(F, "bio_weight", R.wt, "role", "weight", "static", "nba_ref.players")
    add(F, "bio_age", R.age - (2026 - sy), "context", "age at season (backed out of current snapshot)", "static", "nba_ref.players")
    add(F, "bio_experience", sy - R.draft_year, "context", "seasons since draft", "static", "nba_ref.players"); add(F, "bio_draft_pick", R.draft_number.fillna(70), "context", "draft pick (70 = undrafted/unknown)", "static", "nba_ref.players")
    ds_ = (R.d - R.d_last).dt.days
    add(F, "ctx_days_since_game", ds_, "context", "days since own last game", "as-of")
    add(F, "ctx_rookie_early", ((sy - R.draft_year == 0) & (R.games_career < 25)).astype(float), "context", "rookie in first 25 games", "as-of")
    add(F, "ctx_new_team", (R.tid != R.tid_last).astype(float), "context", "playing for a different team than last game", "as-of")
    add(F, "ctx_new_season", (R.season.astype(str) != R.season_last).astype(float), "context", "first game of the season for him", "as-of")
    R = pd.concat([R, pd.DataFrame(F)], axis=1)
    # games with team, team games missed, DNP / rest frequency
    tg = {t: (g.d.values, g.gid.values, g.b2b.values) for t, g in T.groupby("tid")}
    pg = {p: (g.d.values, g.tid.values, g.gid.values) for p, g in D["G"].groupby("pid")}
    n = len(R); cols = ["ctx_games_with_team", "ctx_missed_last10_tg", "ctx_dnp_rate30", "ctx_b2b_play_rate", "ctx_missed_b2b_vs_other", "ctx_games_since_return", "ctx_last_gap_games", "ctx_post_trade", "ctx_team_b2b_today", "ctx_season_game_no"]
    M = np.full((n, len(cols)), np.nan)
    for i, (d, pid, tid) in enumerate(zip(R.d.values, R.pid.values, R.tid.values)):
        t = tg.get(tid)
        if t is None: continue
        td, tgid, tb = t; j = np.searchsorted(td, d)
        season_start = np.datetime64(f"{str(R.season.values[i])[:4]}-09-01")
        M[i, 9] = j - np.searchsorted(td, season_start)
        if j > 0: M[i, 8] = float((d - td[j - 1]) / np.timedelta64(1, "D") == 1)
        p = pg.get(pid)
        if p is None: continue
        pd_, ptid, pgid = p; h = np.searchsorted(pd_, d)
        if h == 0: continue
        same = ptid[:h] == tid; nw = 0
        while nw < h and same[h - 1 - nw]: nw += 1
        M[i, 0] = nw
        if nw == 0: M[i, 7] = 1; continue
        first = pd_[h - nw]; a = max(np.searchsorted(td, first), j - 30)
        if j <= a: continue
        played = np.isin(tgid[a:j], pgid[max(h - 45, 0):h])
        M[i, 2] = 1 - played.mean(); M[i, 1] = (~played[-10:]).sum()
        bb = tb[a:j] == 1
        if bb.any():
            M[i, 3] = played[bb].mean(); M[i, 4] = (1 - played[bb].mean()) - (1 - played[~bb].mean()) if (~bb).any() else np.nan
        # games since the latest 3+ game absence
        miss = 0; since = None; gap = 0; run_play = 0
        for v in played[::-1]:
            if v:
                if miss >= 3: since = run_play; gap = miss; break
                miss = 0; run_play += 1
            else: miss += 1
        if since is None and miss >= 3: since = run_play; gap = miss
        M[i, 5] = since if since is not None else 30; M[i, 6] = gap
        M[i, 7] = float(nw <= 10 and h > nw)
    descs = ["consecutive games with current team", "team games missed in last 10", "share of last 30 team games missed (DNP/rest/injury) since joining", "share of b2b second nights played", "b2b miss rate minus other miss rate (load management)", "games played since last 3+ game absence (30 = none)", "length of that absence", "first 10 games after a team change", "today is team's b2b second night", "team game number this season"]
    F = {}
    for c, ds2, v in zip(cols, descs, M.T): add(F, c, v, "context", ds2, "as-of", "player and team game logs, schedule")
    R = pd.concat([R, pd.DataFrame(F)], axis=1)
    R, arch = archetypes(R, S, P)
    # simple projection pieces carried for the tests
    for c in ["ew_min"] + [f"rate_{s}" for s in STATS] + [f"m{w}_{s}" for w in (5, 10) for s in STATS] + ["m10_min"]:
        DICT[c] = ("base", "projection control variable " + c, "as-of", "nba_stats.player_game_log")
    R = R[R.d_last.notna()].sort_values(["d", "pid"]).reset_index(drop=True)
    return R, arch

def feature_cols(R): return [c for c in DICT if c in R.columns]

def leak_audit(D, R, ndates):
    dates = np.sort(R.d.unique()); pick = dates[np.linspace(40, len(dates) - 1, ndates).astype(int)]
    cols = feature_cols(R)
    for d in pick:
        D2 = dict(G=D["G"][D["G"].d < d].reset_index(drop=True), T=D["T"][D["T"].d < d].reset_index(drop=True), P=D["P"], L=D["L"][D["L"].d < d],
                  U=D["U"][D["U"].d <= d])
        # injury status of the target date is pre-game information and stays; outcomes of d and later are removed
        R2, _ = build(D2, dates=[d])
        a = R[R.d == d].sort_values("pid"); b = R2.sort_values("pid")
        a = a.set_index("pid"); b = b.set_index("pid").reindex(a.index)
        diff = 0; bad = []
        for c in cols:
            x = a[c].values.astype(float); y = b[c].values.astype(float)
            m = ~((np.isnan(x) & np.isnan(y)) | (np.abs(x - y) <= 1e-4 * (1 + np.abs(x))))
            if m.sum(): bad.append((c, int(m.sum()))); diff += int(m.sum())
        emit("leak", [dict(date=str(d)[:10], rows=len(a), features=len(cols), values=len(a) * len(cols), different=diff, examples=str(bad[:8]))])

def write_store(R):
    cols = feature_cols(R)
    with C.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_profile_player")   # own table
        cur.execute("CREATE TABLE nba_research.x2_profile_player (game_date date, player_id int, season text, team_id int, game_id int, " + ", ".join(f'"{c}" real' for c in cols) + ")")
        M = np.column_stack([R[c].values.astype(np.float32) for c in cols])
        head = list(zip(R.d.dt.strftime("%Y-%m-%d"), R.pid.astype(int), R.season.astype(str), R.tid.astype(int), R.gid.astype(int)))
        for a in range(0, len(R), 10000):
            buf = io.StringIO()
            for h, row in zip(head[a:a + 10000], M[a:a + 10000]):
                buf.write("\t".join(map(str, h)) + "\t" + "\t".join("\\N" if not np.isfinite(v) else "%.5g" % v for v in row) + "\n")
            with cur.copy("COPY nba_research.x2_profile_player FROM STDIN") as cp: cp.write(buf.getvalue())
            log("wrote", min(a + 10000, len(R)))
        cur.execute("CREATE UNIQUE INDEX x2_profile_player_k ON nba_research.x2_profile_player (game_date, player_id)")
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_profile_dict")
        cur.execute("CREATE TABLE nba_research.x2_profile_dict (feature text, block text, definition text, win text, source text, coverage real)")
        with cur.copy("COPY nba_research.x2_profile_dict FROM STDIN") as cp:
            for c in cols: cp.write_row((c, *DICT[c], float(np.isfinite(R[c].values.astype(float)).mean())))
        cur.execute("SELECT pg_total_relation_size('nba_research.x2_profile_player'), pg_total_relation_size('nba_research.x2_profile_dict')")
        s = cur.fetchone()
    emit("store", [dict(rows=len(R), features=len(cols), dates=int(R.d.nunique()), mb=round(s[0] / 1e6, 1), dict_kb=round(s[1] / 1e3, 1))])
    emit("store_season", [dict(season=k, rows=int(v)) for k, v in R.season.value_counts().items()])
    blk = pd.Series([DICT[c][0] for c in cols]).value_counts()
    emit("store_blocks", [dict(block=k, features=int(v)) for k, v in blk.items()])

# ====================================================================== tests
def read_store(where="TRUE"):
    R = q(f"SELECT * FROM nba_research.x2_profile_player WHERE {where}"); R = R.rename(columns=dict(game_date="d", player_id="pid")); R["d"] = pd.to_datetime(R.d)
    dct = q("SELECT feature, block FROM nba_research.x2_profile_dict")
    blocks = {}
    for f, b in zip(dct.feature, dct.block): blocks.setdefault(b, []).append(f)
    return R.sort_values(["d", "pid"]).reset_index(drop=True), blocks

def get_lgb():
    try: import lightgbm as lgb
    except ImportError:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0"]); import lightgbm as lgb
    return lgb

def cse(diff, days):
    """mean and day-clustered SE."""
    m = diff.mean(); s = pd.Series(diff - m).groupby(days).sum().values; return float(m), float(np.sqrt((s ** 2).sum()) / len(diff))

def nbll(y, mu, phi):
    mu = np.maximum(mu, .02); phi = np.clip(phi, 1.02, 25); r = mu / (phi - 1); p = 1 / phi
    return -(gammaln(y + r) - gammaln(r) - gammaln(y + 1) + r * np.log(p) + y * np.log1p(-p))

PBLOCKS = ["role", "minutes", "shape", "consistency", "shot", "rebast", "teammate", "quarter", "splits", "opptype", "context", "line"]
def projection(R, blocks, fit_mask, ev_masks, tag):
    lgb = get_lgb()
    R = R.merge(D_G(), on=["d", "pid"], how="left")
    b2 = q("SELECT prop_id, prop FROM nba_research.x2_base2_props"); PID = dict(zip(b2.prop, b2.prop_id.astype(int)))
    keys_ = ["pts", "reb", "ast", "fg3m", "pra", "stl", "blk", "tov"]
    sel = ", ".join(f"mean[{PID[k]+1 if 0 in PID.values() else PID[k]}] b2_{k}" for k in keys_)
    B = q(f"SELECT game_date d, player_id pid, exp_min b2_em, {sel} FROM nba_research.x2_base2"); B["d"] = pd.to_datetime(B.d)
    A = q("SELECT game_date d, player_id pid, e_min, x_pts, x_reb, x_ast, x_fg3m, x_tov FROM nba_research.x2_avail_minutes WHERE cut=2").drop_duplicates(["d", "pid"]); A["d"] = pd.to_datetime(A.d)
    R = R.merge(B.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left").merge(A, on=["d", "pid"], how="left")
    R = R[R.y_pts.notna() & (R.games_career >= 10)].reset_index(drop=True)
    days = R.d.values
    par = dict(objective="regression", num_leaves=15, learning_rate=.04, min_data_in_leaf=400, feature_fraction=.7, bagging_fraction=.8, bagging_freq=1, lambda_l2=10., verbosity=-1, seed=1, num_threads=4)
    parg = dict(par, objective="gamma", min_data_in_leaf=800)
    fit_mask = fit_mask(R); evs = {k: f(R) for k, f in ev_masks.items()}
    perm = RNG.permutation(len(R))
    for s in keys_:
        if time.time() - T0 > float(os.environ.get("MAX_MIN", "24")) * 60:
            emit("note", [dict(note="time budget reached, stats not run from " + s)]); break
        y = R["y_" + s].values.astype(float)
        for base in (("base2_avail",) if tag == "holdout" else ("base2_avail", "simple")):
            if base == "simple":
                mu = np.maximum(R.ew_min.values * R["rate_" + s].values, .02)
                ctrl = [mu, R.ew_min.values, R.m10_min.values, R[f"m5_{s}"].values, R[f"m10_{s}"].values, R[f"{s}_mean40"].values, R.games_career.values, R.ctx_days_since_game.values]
                ok = np.isfinite(mu)
            else:
                xs = dict(pts=R.x_pts, reb=R.x_reb, ast=R.x_ast, fg3m=R.x_fg3m, tov=R.x_tov, pra=(R.x_pts * R.rate_pts + R.x_reb * R.rate_reb + R.x_ast * R.rate_ast) / (R.rate_pts + R.rate_reb + R.rate_ast)).get(s)
                rr = np.clip(R.e_min.values / np.maximum(R.b2_em.values, 1), .5, 1.8); rr = np.where(np.isfinite(rr), rr, 1.)
                xv = np.ones(len(R)) if xs is None else np.clip(np.nan_to_num(xs.values, nan=1.), .7, 1.4)
                mu = R["b2_" + s].values * rr * xv; ok = np.isfinite(mu); mu = np.where(ok, np.maximum(mu, .02), 1.)
                ctrl = [mu, R.b2_em.values, R.e_min.values, R[f"m5_{s}"].values, R[f"m10_{s}"].values, R[f"{s}_mean40"].values, R.games_career.values, R.ctx_days_since_game.values]
            Xc_ = np.column_stack(ctrl).astype(np.float32); sc = np.sqrt(mu + .5); t = (y - mu) / sc
            tr = fit_mask & ok
            def run(cols, permute=False):
                if cols:
                    Xb = R[cols].values.astype(np.float32); Xb = Xb[perm] if permute else Xb; X = np.column_stack([Xc_, Xb])
                else: X = Xc_
                cat = [Xc_.shape[1] + cols.index("arch_id")] if "arch_id" in cols else "auto"
                m = lgb.train(par, lgb.Dataset(X[tr], t[tr], categorical_feature=cat), 150)
                mh = np.maximum(mu + m.predict(X) * sc, .02)
                z = np.minimum((y - mh) ** 2 / np.maximum(mh, .1), 60) + 1e-3
                g = lgb.train(parg, lgb.Dataset(X[tr], z[tr], categorical_feature=cat), 70)
                return mh, g.predict(X), m
            mh0, ph0, _ = run([])
            todo = [(b, blocks.get(b, []), False) for b in PBLOCKS] + [("ALL", sum((blocks.get(b, []) for b in PBLOCKS), []), False), ("ALL_shuffled", sum((blocks.get(b, []) for b in PBLOCKS), []), True)]
            for name, cols, pm_ in todo:
                mh, ph, m = run(cols, pm_)
                if name == "ALL":
                    imp = pd.Series(m.feature_importance("gain")[Xc_.shape[1]:], index=cols).sort_values(ascending=False).head(15)
                    emit("importance", [dict(tag=tag, stat=s, base=base, top=", ".join(f"{k}:{v:.0f}" for k, v in imp.items()))])
                for ev, em in evs.items():
                    e = em & ok
                    if not e.any(): continue
                    mae0 = np.abs(y - mh0)[e]; mae1 = np.abs(y - mh)[e]
                    se0 = (y - mh0)[e] ** 2; se1 = (y - mh)[e] ** 2
                    l0 = nbll(y[e], mh0[e], ph0[e]); lm = nbll(y[e], mh[e], ph0[e]); ld = nbll(y[e], mh[e], ph[e])
                    a, b_ = cse(mae0 - mae1, days[e]); c, d_ = cse(se0 - se1, days[e]); f, g_ = cse(l0 - lm, days[e]); h, i_ = cse(lm - ld, days[e])
                    emit("proj", [dict(tag=tag, stat=s, base=base, block=name, ev=ev, n=int(e.sum()), mae_ctrl=float(mae0.mean()), mae_gain_pct=100 * a / mae0.mean(), mae_z=a / b_ if b_ else 0,
                                       mse_gain_pct=100 * c / se0.mean(), mse_z=c / d_ if d_ else 0, ll_ctrl=float(l0.mean()), ll_mean_gain=f, ll_mean_z=f / g_ if g_ else 0, ll_disp_gain=h, ll_disp_z=h / i_ if i_ else 0)])
            log(tag, s, base, "done")
        save()

_DG = None
def D_G():
    global _DG
    if _DG is None:
        g = pd.concat([q(f"SELECT {num('player_id')} pid, game_date d, pts y_pts, reb y_reb, ast y_ast, fg3m y_fg3m, stl y_stl, blk y_blk, tov y_tov FROM nba_stats.player_game_log{s} WHERE min>0") for s in ("", "_postseason")])
        g["d"] = pd.to_datetime(g.d); g = g.drop_duplicates(["d", "pid"])
        g["y_pra"] = g.y_pts + g.y_reb + g.y_ast; _DG = g
    return _DG

# ---------------------------------------------------------------- legs
PROPMAP = dict(points="pts", rebounds="reb", assists="ast", threes_made="fg3m", steals="stl", blocks="blk", turnovers="tov", pra="pra", pts_reb="pr", pts_ast="pa", reb_ast="ra", stocks="stocks", fantasy_score="fantasy",
               fga="fga", fgm="fgm", fta="fta", ftm="ftm", threes_attempted="fg3a", two_pointers_attempted="fg2a", two_pointers_made="fg2m", oreb="oreb", dreb="dreb", personal_fouls="pf")
BE = dict(prizepicks=.5503, betr=.5503, underdog=.5346)
def arr(s, n): return np.array([np.fromstring(x[1:-1].replace("NULL", "nan"), sep=",") for x in s], float).reshape(len(s), n)
def cdf(isg, mu, phi, k):
    mu = np.maximum(mu, .01); out = np.zeros(len(mu))
    if isg.any(): out[isg] = gammainc(mu[isg] / phi[isg], np.maximum(k[isg], 1e-6) / phi[isg])
    n = ~isg
    if n.any():
        m, f, kk = mu[n], np.maximum(phi[n], 1.02), np.floor(k[n] + 1e-9)
        out[n] = np.where(kk < 0, 0., betainc(m / (f - 1), np.maximum(kk, 0) + 1, 1 / f))
    return out
def pover(isg, mu, phi, line, G):
    def g(u):
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u))
        return G[r, i] * (1 - f) + G[r, i + 1] * f
    integer = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    hi = g(cdf(isg, mu, phi, line)); lo = np.where(integer, g(cdf(isg, mu, phi, line - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)

def load_legs(where):
    L = q(f"""SELECT game_date d, app, player_id pid, prop, line::float8 AS line, side, won, p_mkt, n_books, spread, stat_actual FROM nba_research.x2_legs
        WHERE {where} AND line_type='regular' AND playable AND NOT is_alt AND player_id IS NOT NULL AND app IN ('prizepicks','underdog','betr','sleeper','fliff')""")
    L["d"] = pd.to_datetime(L.d); L = L[L["prop"].isin(PROPMAP)]
    L = L.sort_values(["d", "app", "pid", "prop", "side", "line"], kind="stable").drop_duplicates(["d", "app", "pid", "prop", "side"]).reset_index(drop=True)
    PR = q("SELECT prop_id, prop, dist FROM nba_research.x2_base2_props ORDER BY prop_id"); PIDX = {p: i for i, p in enumerate(PR.prop)}; NP = len(PR); ISG = (PR.dist == "gamma").values
    CT = q("SELECT prop_id, month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal ORDER BY 1,2,3"); CAL = {k: (v.mu_from.values.astype(float), arr(v.g, 51)) for k, v in CT.groupby(["prop_id", "month"])}
    B = q(f"SELECT game_date d, player_id pid, exp_min, mean, phi FROM nba_research.x2_base2 WHERE {where}").drop_duplicates(["d", "pid"]); B["d"] = pd.to_datetime(B.d)
    A = q(f"SELECT game_date d, player_id pid, e_min, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM nba_research.x2_avail_minutes WHERE cut=2 AND {where}").drop_duplicates(["d", "pid"]); A["d"] = pd.to_datetime(A.d)
    key = pd.MultiIndex.from_arrays([L.d.values, L.pid.values.astype(float)])
    bi = pd.MultiIndex.from_arrays([B.d.values, B.pid.values.astype(float)]).get_indexer(key)
    ai = pd.MultiIndex.from_arrays([A.d.values, A.pid.values.astype(float)]).get_indexer(key)
    mean = arr(B["mean"], NP); phi_ = arr(B["phi"], NP); em = B.exp_min.values.astype(float)
    bp = L["prop"].map(PROPMAP).values; pi = np.array([PIDX.get(x, -1) for x in bp])
    has = (bi >= 0) & (pi >= 0); mu = np.full(len(L), np.nan); phi = np.full(len(L), np.nan)
    mu[has] = mean[bi[has], pi[has]]; phi[has] = phi_[bi[has], pi[has]]; has &= np.isfinite(mu) & np.isfinite(phi)
    AV = dict(pts="x_pts", reb="x_reb", ast="x_ast", fg3m="x_fg3m", fga="x_fga", fta="x_fta", tov="x_tov")
    COMBOS = dict(pra=dict(pts=1, reb=1, ast=1), pr=dict(pts=1, reb=1), pa=dict(pts=1, ast=1), ra=dict(reb=1, ast=1), stocks=dict(stl=1, blk=1), fantasy=dict(pts=1, reb=1.2, ast=1.5, stl=3, blk=3, tov=-1))
    adj = mu.copy()
    for p in np.unique(bp.astype(str)):
        r = np.flatnonzero((bp == p) & has & (ai >= 0))
        if not len(r): continue
        if p in AV: x = A[AV[p]].values[ai[r]].astype(float)
        else:
            num_ = 0.; den = 0.
            for k, w in COMBOS.get(p, {p: 1}).items():
                mk = mean[bi[r], PIDX[k]] if k in PIDX else 0.
                xx = A[AV[k]].values[ai[r]].astype(float) if k in AV else 1.
                num_ = num_ + w * mk * xx; den = den + w * mk
            x = np.where(np.abs(den) > 1e-6, num_ / np.where(den == 0, 1, den), 1.) * np.ones(len(r))
        rr = np.clip(A.e_min.values[ai[r]] / np.maximum(em[bi[r]], 1.), .5, 1.8)
        v = mu[r] * rr * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4); adj[r] = np.where(np.isfinite(v), v, mu[r])
    Gm = np.tile(np.linspace(0, 1, 51), (len(L), 1)); hidx = np.flatnonzero(has); ym = L.d.dt.strftime("%Y-%m").values
    for (p, m), ix in pd.DataFrame({"p": pi[has], "m": ym[has]}).groupby(["p", "m"]).indices.items():
        k = (PR.prop_id.values[p], m)
        if k in CAL:
            fr, maps = CAL[k]; r = hidx[ix]; Gm[r] = maps[np.clip(np.searchsorted(fr, mu[r], side="right") - 1, 0, len(fr) - 1)]
    po = np.full(len(L), np.nan); po[has] = pover(ISG[pi[has]], adj[has], phi[has], L.line.values[has], Gm[has])
    L["pb"] = np.where(L.side == "O", po, 1 - po); L["bp"] = bp
    L = L[np.isfinite(L.pb)].reset_index(drop=True)
    L["y"] = L.won.astype(float)
    log("legs", len(L), "mean pb", round(float(L.pb.mean()), 3))
    return L

CORE = dict(pts="pts", reb="reb", ast="ast", fg3m="fg3m", pra="pra", pr="pra", pa="pra", ra="reb", stl="stl", blk="blk", stocks="blk", tov="tov", fga="pts", fgm="pts", fta="pts", ftm="pts", fg3a="fg3m", fg2a="pts", fg2m="pts", oreb="reb", dreb="reb", pf="tov", fantasy="pra")
FAMS = ["cv", "skew", "zero", "boom", "bust", "boombust", "floor", "ceil", "meanmed", "ovmed20", "ac1", "formpred", "form5z"]
def join_legs(L, R):
    """attach the profile; per-stat features are collapsed to the leg's own stat (own_*)."""
    X = L.merge(R.drop(columns=["season", "team_id", "game_id"]), on=["d", "pid"], how="inner").reset_index(drop=True)
    st = X.bp.map(CORE).fillna("pts").values
    own = {}
    for f in FAMS + ["mean40"]:
        v = np.full(len(X), np.nan)
        for s in STATS:
            m = st == s; v[m] = X[f"{s}_{f}"].values[m]
        own["own_" + f] = v
    lnst = np.where(np.isin(st, ["pts", "reb", "ast", "pra", "fg3m"]), st, "")
    for f in ["ov10", "ov20", "ov40", "res", "ressd", "respect", "react", "afterbig", "prevline", "prevact"]:
        v = np.full(len(X), np.nan)
        for s in ("pts", "reb", "ast", "pra", "fg3m"):
            m = (lnst == s) & (X.bp.values == s); c = f"ln_{s}_{f}"
            if c in X: v[m] = X[c].values[m]
        own["own_ln_" + f] = v
    X = pd.concat([X, pd.DataFrame(own)], axis=1)
    X["own_line_move"] = (X.line - X.own_ln_prevline) / np.sqrt(X.line + 1)
    X["own_prev_spike"] = (X.own_ln_prevact - X.own_ln_prevline) / np.sqrt(X.own_ln_prevline + 1)
    X["own_line_vs_mean40"] = (X.line - X.own_mean40) / np.sqrt(X.line + 1)
    X["own_side_line_vs_mean40"] = np.where(X.side == "O", 1, -1) * X.own_line_vs_mean40
    return X

def leg_features(X, blocks):
    own = [c for c in X.columns if c.startswith("own_")]
    other = [c for b in ("role", "minutes", "shot", "rebast", "teammate", "quarter", "splits", "opptype", "context") for c in blocks.get(b, [])]
    ln = [c for c in blocks.get("line", []) if c.startswith(("ln_all", "ln_prizepicks", "ln_underdog", "ln_betr"))]
    return [c for c in own + other + ln if c in X.columns and c not in ("own_ln_prevline", "own_ln_prevact", "own_mean40")]

def screen(X, blocks):
    """tercile-contrast of each feature inside the baseline-favoured pool; dev FDR, validation confirmation, shuffled-outcome placebo."""
    from scipy import sparse
    from scipy.stats import norm
    P = X[(X.pb >= .55) & X.y.notna() & X.app.isin(["prizepicks", "underdog", "betr"])].reset_index(drop=True)
    P["pbk"] = np.digitize(P.pb, [.6, .65, .72]); P["per"] = np.where(P.d <= DEV_END, "dev", "val")
    P["sy"] = P.d.dt.year - (P.d.dt.month < 8)
    feats = leg_features(P, blocks); rows = []; PL = []
    for (app, side, per), g in P.groupby(["app", "side", "per"]):
        g = g.sort_values("d"); y = g.y.values
        ck = g.groupby(["bp", "pbk", "sy"]).ngroup().values
        days = g.d.values; starts = np.flatnonzero(np.r_[True, days[1:] != days[:-1]])
        M = g[feats].values.astype(float)
        if per == "dev":
            lo = np.nanquantile(M, 1 / 3, 0); hi = np.nanquantile(M, 2 / 3, 0); screen.th[(app, side)] = (lo, hi)
        lo, hi = screen.th[(app, side)]
        H = (M > hi); Lw = (M <= lo) & np.isfinite(M); H &= np.isfinite(M)
        nh = H.sum(0); nl = Lw.sum(0)
        Hs = sparse.csr_matrix(H.astype(np.float64)); Ls_ = sparse.csr_matrix(Lw.astype(np.float64))
        nd = len(starts); dayno = np.repeat(np.arange(nd), np.diff(np.r_[starts, len(y)]))
        Dm = sparse.csr_matrix((np.ones(len(y)), (dayno, np.arange(len(y)))), shape=(nd, len(y)))
        ch = (Dm @ Hs).toarray() / np.maximum(nh, 1); cl = (Dm @ Ls_).toarray() / np.maximum(nl, 1); cnt = np.bincount(ck)
        def eff(yy):
            r = yy - (np.bincount(ck, yy) / cnt)[ck]
            mh = (Hs.T @ r) / np.maximum(nh, 1); ml = (Ls_.T @ r) / np.maximum(nl, 1); e = mh - ml
            Dr = sparse.csr_matrix((r, (dayno, np.arange(len(r)))), shape=(nd, len(r)))
            S_ = (Dr @ Hs).toarray() / np.maximum(nh, 1) - ch * mh - ((Dr @ Ls_).toarray() / np.maximum(nl, 1) - cl * ml)
            se = np.sqrt((S_ ** 2).sum(0))
            return e, np.where(se > 0, e / np.where(se == 0, 1, se), 0)
        e, z = eff(y)
        valid = (nh >= 200) & (nl >= 200)
        for j, f in enumerate(feats):
            if valid[j]: rows.append(dict(app=app, side=side, per=per, feature=f, n_hi=int(nh[j]), n_lo=int(nl[j]), eff=float(e[j]), z=float(z[j])))
        if per == "dev":
            grp = g.groupby(["d", "bp"]).ngroup().values
            for rep in range(20):
                o = np.lexsort((RNG.random(len(y)), grp)); ys = y.copy(); ys[np.argsort(grp, kind="stable")] = y[o]
                _, zs = eff(ys); PL.append((rep, app, side, zs[valid]))
        log("screen", app, side, per, len(g))
    T = pd.DataFrame(rows)
    dv = T[T.per == "dev"].copy(); vl = T[T.per == "val"][["app", "side", "feature", "eff", "z"]].rename(columns=dict(eff="eff_v", z="z_v"))
    J = dv.merge(vl, on=["app", "side", "feature"], how="left")
    def bh(z, q_=.10):
        p = 2 * norm.sf(np.abs(z)); o = np.argsort(p); ok = p[o] <= q_ * np.arange(1, len(p) + 1) / len(p)
        k = np.flatnonzero(ok).max() + 1 if ok.any() else 0; s = np.zeros(len(p), bool); s[o[:k]] = True; return s
    J["fdr"] = bh(J.z.values)
    J["conf"] = J.fdr & (np.sign(J.eff) == np.sign(J.eff_v)) & (J.z_v.abs() >= 1)
    pl_fdr, pl_z2, pl_z3, pl_max = [], [], [], []
    for rep in range(20):
        z = np.concatenate([p[3] for p in PL if p[0] == rep]); pl_fdr.append(bh(z).sum()); pl_z2.append((np.abs(z) >= 2).sum()); pl_z3.append((np.abs(z) >= 3).sum()); pl_max.append(np.abs(z).max())
    emit("screen_summary", [dict(tests=len(J), fdr_real=int(J.fdr.sum()), fdr_placebo_mean=float(np.mean(pl_fdr)), fdr_placebo_max=int(np.max(pl_fdr)), z2_real=int((J.z.abs() >= 2).sum()), z2_placebo=float(np.mean(pl_z2)),
                                  z3_real=int((J.z.abs() >= 3).sum()), z3_placebo=float(np.mean(pl_z3)), maxz_real=float(J.z.abs().max()), maxz_placebo=float(np.mean(pl_max)), fdr_and_val=int(J.conf.sum()),
                                  val_same_sign_share_of_fdr=float((np.sign(J.eff) == np.sign(J.eff_v))[J.fdr].mean()) if J.fdr.any() else None,
                                  val_same_sign_share_all=float((np.sign(J.eff) == np.sign(J.eff_v))[J.eff_v.notna()].mean()))])
    emit("screen", J[J.fdr | (J.z.abs() >= 3)].sort_values("z", key=abs, ascending=False).head(150)[["app", "side", "feature", "n_hi", "n_lo", "eff", "z", "eff_v", "z_v", "fdr", "conf"]].to_dict("records"))
    # features confirmed in 2+ app-sides of the same side
    c = J[J.z.abs() >= 2].assign(sg=lambda t: np.sign(t.eff))
    c = c[(np.sign(c.eff_v) == c.sg) & (c.z_v.abs() >= 1)].groupby(["side", "feature", "sg"]).agg(apps=("app", "nunique"), eff=("eff", "mean"), eff_v=("eff_v", "mean")).reset_index()
    emit("screen_multi", c[c.apps >= 2].sort_values(["apps", "eff_v"], ascending=False).head(60).to_dict("records"))
screen.th = {}

def leg_model(X, blocks, fit, evs, tag):
    """does a profile block add to [baseline prob, market prob] on graded legs? log loss."""
    lgb = get_lgb()
    for app in ("prizepicks", "underdog", "betr"):
        g = X[(X.app == app) & X.y.notna()].reset_index(drop=True)
        if not len(g): continue
        lg = lambda p: np.log(np.clip(p, .02, .98) / (1 - np.clip(p, .02, .98)))
        pm = g.p_mkt.values.astype(float)
        base = np.column_stack([lg(g.pb.values), np.where(np.isfinite(pm), lg(np.nan_to_num(pm, nan=.5)), 0), np.isfinite(pm), (g.side == "O").astype(float), pd.factorize(g.bp, sort=True)[0]]).astype(np.float32)
        tr = fit(g); y = g.y.values
        par = dict(objective="binary", num_leaves=15, learning_rate=.01, min_data_in_leaf=1500, feature_fraction=.6, bagging_fraction=.8, bagging_freq=1, lambda_l2=30., verbosity=-1, seed=1, num_threads=4)
        def run(cols):
            Xm = base if not cols else np.column_stack([base, g[cols].values.astype(np.float32)])
            m = lgb.train(par, lgb.Dataset(Xm[tr], y[tr]), 250); p = np.clip(m.predict(Xm), .01, .99); return p, -(y * np.log(p) + (1 - y) * np.log(1 - p))
        p0, l0 = run([])
        sets = {"shape_consistency": [f"own_{f}" for f in FAMS], "line": [c for c in leg_features(g, blocks) if c.startswith(("own_ln", "own_line", "own_prev", "own_side", "ln_"))]}
        for b in ("role", "minutes", "shot", "teammate", "quarter", "splits", "opptype", "context"):
            sets[b] = [c for c in blocks.get(b, []) if c in g.columns]
        sets["ALL"] = leg_features(g, blocks)
        for name, cols in sets.items():
            p1, l1 = run(cols)
            for ev, f in evs.items():
                e = f(g)
                if not e.any(): continue
                m_, se = cse(l0[e] - l1[e], g.d.values[e])
                # top-20 a day per side, one leg per player
                out = dict(tag=tag, app=app, ev=ev, block=name, n=int(e.sum()), ll_ctrl=float(l0[e].mean()), ll_gain=m_, z=m_ / se if se else 0)
                for side in ("U", "O"):
                    s = g[e & (g.side == side).values].assign(k0=p0[e & (g.side == side).values], k1=p1[e & (g.side == side).values])
                    for nm_, k in (("c", "k0"), ("b", "k1")):
                        t = s.sort_values(["d", k], ascending=[True, False]).drop_duplicates(["d", "pid"]); t = t[t.groupby("d").cumcount() < 20]
                        out[f"top20{side}_{nm_}"] = float(t.y.mean()) if len(t) else None
                emit("legmodel", [out])
        log("legmodel", app, "done")

# ---------------------------------------------------------------- pre-registered rules
def cond_fn(ref):
    """rule -> (side, mask function). Thresholds are terciles of development PrizePicks legs only."""
    def t(c): return np.nanquantile(ref[c].values.astype(float), [1 / 3, 2 / 3])
    R = {
     "R1_U_boombust_after_spike": ("U", lambda s: (s.own_boombust >= t("own_boombust")[1]) & (s.own_prev_spike > .5) & (s.own_line_move > 0)),
     "R2_U_high_min_volatility": ("U", lambda s: s.min_sd40 >= t("min_sd40")[1]),
     "R3_O_stable_min_low_var_gap": ("O", lambda s: (s.min_within4_exp >= t("min_within4_exp")[1]) & (s.own_cv <= t("own_cv")[0]) & (s.pb >= .55)),
     "R4_U_garbage_time_big_spread": ("U", lambda s: (s.min_blow_minus_close <= t("min_blow_minus_close")[0]) & (s.spread.abs() >= 8)),
     "R5_O_key_teammate_out_dependent": ("O", lambda s: (s.tm_big_out_x_reb + s.tm_cre_out_x_ast + s.tm_sco_out_x_pts) > 0),
     "R6_U_line_rich_vs_own_mean": ("U", lambda s: s.own_line_vs_mean40 >= t("own_line_vs_mean40")[1]),
     "R7_U_right_skew": ("U", lambda s: s.own_meanmed >= t("own_meanmed")[1]),
    }
    R.update(EXTRA_RULES(t))
    return R
def EXTRA_RULES(t):
    # pre-registered 2026-12-24 from the dev + validation screen only, committed before the hold-out run
    return {
     "R8_O_young_players": ("O", lambda s: s.bio_experience <= t("bio_experience")[0]),
     "R9_O_low_rest_minute_swing": ("O", lambda s: s.rest2_min <= t("rest2_min")[0]),
     "R10_U_minutes_trending_up": ("U", lambda s: s.min_trend_5_40 >= t("min_trend_5_40")[1]),
    }

def rules(X, ref, evs, tag, apps=("prizepicks", "underdog", "betr")):
    for nm_, (side, f) in cond_fn(ref).items():
        for app in apps:
            be = BE.get(app, .55)
            g = X[(X.app == app) & (X.side == side)]
            if not len(g): continue
            m = f(g).fillna(False).values.astype(bool)
            for ev, e_ in evs.items():
                e = e_(g); s = g[e]; mm = m[e]
                if not len(s): continue
                def top(t):
                    t = t.sort_values(["d", "pb", "pid"], ascending=[True, False, True]).drop_duplicates(["d", "pid"]); return t[t.groupby("d").cumcount() < 20]
                A = top(s[mm]); B = top(s); An, Bn = A[A.y.notna()], B[B.y.notna()]
                if len(An) < 30:
                    emit("rules", [dict(tag=tag, rule=nm_, app=app, ev=ev, legs=len(An), note="too few")]); continue
                days = np.union1d(An.d.unique(), Bn.d.unique())
                def daily(t): a = t.groupby("d").y.agg(["sum", "size"]).reindex(days).fillna(0); return a["sum"].values, a["size"].values
                sa, ca = daily(An); sb, cb = daily(Bn)
                ix = RNG.integers(0, len(days), (4000, len(days)))
                ha = sa[ix].sum(1) / np.maximum(ca[ix].sum(1), 1); hb = sb[ix].sum(1) / np.maximum(cb[ix].sum(1), 1)
                # control: the same condition flags dealt to random players of the same day and prop
                sr = s.reset_index(drop=True); grp = sr.groupby(["d", "bp"]).ngroup().values; base_order = np.argsort(grp, kind="stable"); null = []
                srt = np.lexsort((sr.pid.values, -sr.pb.values, sr.d.values)); dpc = sr.groupby(["d", "pid"]).ngroup().values[srt]; dc = sr.d.values[srt]; ys_ = sr.y.values[srt]
                for _ in range(200):
                    o = np.lexsort((RNG.random(len(sr)), grp)); m2 = np.empty(len(sr), bool); m2[base_order] = mm[o]
                    ix2 = np.flatnonzero(m2[srt]); _, first = np.unique(dpc[ix2], return_index=True); ix2 = ix2[np.sort(first)]
                    dd = dc[ix2]; start = np.flatnonzero(np.r_[True, dd[1:] != dd[:-1]]) if len(dd) else np.array([], int)
                    rank = np.arange(len(dd)) - np.repeat(start, np.diff(np.r_[start, len(dd)])); null.append(np.nanmean(ys_[ix2[rank < 20]]))
                null = np.array(null)
                hit = An.y.mean()
                emit("rules", [dict(tag=tag, rule=nm_, app=app, ev=ev, legs=len(An), per_day=round(len(An) / max(An.d.nunique(), 1), 1), hit=float(hit), hit_lo=float(np.quantile(ha, .025)), hit_hi=float(np.quantile(ha, .975)),
                                    roi_pct=100 * (hit / be - 1), base_hit=float(Bn.y.mean()), uplift_pts=100 * (hit - Bn.y.mean()), up_lo=100 * float(np.quantile(ha - hb, .025)), up_hi=100 * float(np.quantile(ha - hb, .975)),
                                    placebo_mean=float(np.nanmean(null)), placebo_p95=float(np.nanquantile(null, .95)), p=float((1 + (null >= hit).sum()) / (1 + len(null))))])

def main():
    if STAGE in ("sample", "build"):
        D = load_raw()
        if STAGE == "sample":
            dates = list(pd.to_datetime(["2025-01-15", "2026-01-15", "2026-12-15"]))
            R, arch = build(D, dates); log("sample rows", len(R), "features", len(feature_cols(R)))
            cov = {c: float(np.isfinite(R[c].values.astype(float)).mean()) for c in feature_cols(R)}
            emit("sample", [dict(rows=len(R), features=len(cov), low_cov=str({k: round(v, 2) for k, v in cov.items() if v < .4}))])
            emit("arch", arch)
        else:
            R, arch = build(D); log("built", len(R), len(feature_cols(R)))
            emit("arch", arch); write_store(R); save()
            leak_audit(D, R, 5)
        save(); return
    hold = STAGE == "holdout"
    R, blocks = read_store("TRUE" if hold else f"game_date < '{HOLD}'")
    log("store", R.shape)
    per = lambda a, b: (lambda g: ((g.d >= a) & (g.d <= b)).values)
    if hold:
        fit = per("2024-10-01", VAL_END); evs = {"holdout_2026_27": per(HOLD, "2027-12-31")}
    else:
        fit = per("2024-10-01", DEV_END); evs = {"val": per("2026-02-01", VAL_END)}
    X = join_legs(load_legs("TRUE" if hold else f"game_date < '{HOLD}'"), R)
    log("joined legs", len(X))
    ref = X[(X.d <= DEV_END) & (X.app == "prizepicks")]
    if hold:
        rules(X, ref, evs, STAGE, apps=("prizepicks", "underdog", "betr", "sleeper", "fliff")); save()
    else:
        rules(X, ref, {"dev": per("2024-10-01", DEV_END), "val": evs["val"]}, STAGE); save()
        screen(X, blocks); save()
    leg_model(X, blocks, fit, evs, STAGE); save()
    projection(R, blocks, fit, evs, STAGE); save()
    log("done")

main()
