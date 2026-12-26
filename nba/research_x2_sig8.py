#!/usr/bin/env python3
"""X2 SIG8: signals (step 3) and gates (step 6) on the NEW candidate pools (f2.1 value Lower legs per app, Fliff published ranking).
Research only, paper only, NBA. Writes only nba_research.x2_sig8_out (aggregates). Official settlement and the slip builder are
imported (not edited) from research_x2_slate7 / research_x2_settle. Run: nba-research-run.yml script=research_x2_sig8.py
Protocol: buckets, worst bucket, boosts, survivors and gates are chosen on development (and confirmed on validation); 2026-27 is read after.
UD/PP/BE: dev < 2026-02-01, val 2026-02-01..06-30, test 2026-27. SL/FL/FP (one season): dev = 10-20..11-20, val = 11-21.. (walk forward),
plus TRANSFER: the same rule learned on UD+PP history applied to the app untouched."""
import json, math, os, time, warnings
import multiprocessing as mp
import numpy as np
import pandas as pd
import research_x2_slate7 as S7
import research_x2_settle as SE

warnings.filterwarnings("ignore")
T0 = time.time()
END = "2026-12-22"
NS = "nba_research."
NPOOL = 40                                   # pool depth per day (one per player), by value
NNULL = int(os.environ.get("NNULL", "150"))
GS = int(os.environ.get("GS", "30"))         # random pairings for slip tables
CODE = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}
BE = {"prizepicks": .5503, "underdog": math.sqrt(1 / 3.5), "betr": .55, "sleeper": None, "fliff": None}
POOLS = {"UD": "underdog", "PP": "prizepicks", "PPW": "prizepicks", "BE": "betr", "SL": "sleeper", "FL": "fliff", "FP": "fliff"}
LONG = ("UD", "PP", "PPW", "BE")
G = {}


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def season(d):
    return "24-25" if d < "2025-07-01" else "25-26" if d < "2026-07-01" else "26-27"


def nid(x):
    s = str(x).replace("nba_", "").split(".")[0]
    return int(s) if s.isdigit() else -1


# ------------------------------------------------------------------ load
LEGCOLS = ("l.game_date d, l.name_key nk, l.player_id pid, l.prop, l.line::float8 line, l.line_type lt, coalesce(l.mult,1) m, l.team, l.opp, "
           "l.is_home::int hm, l.game_id game, s.status::text st, sc.p_win pw, sc.p_base pb, l.p_mkt, l.n_books, l.p_pin, l.p_dk, l.p_fd, "
           "l.p_mgm, l.p_bov, l.p_nov, l.p_px, l.hr5, l.hr10, l.hr20, l.hr_season, l.mean10, l.sd10, l.mean20, l.min5, l.min10, l.gp, "
           "l.spread, l.total, l.mins_to_tip, l.commence_time::text ct")


def pool_sql(app, a, b):
    lt = "('regular','lower_payout','higher_payout')" if app == "underdog" else "('regular')"
    ss = {"prizepicks": "l.side_status IN (1,2) AND coalesce(l.special,0) IN (0,3)", "underdog": "l.side_status=1 AND l.special=0 AND l.prediction_market IS NOT TRUE",
          "betr": "l.side_status=1 AND coalesce(l.special,0)=0", "sleeper": "coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0",
          "fliff": "coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0"}[app]
    return (f"SELECT {LEGCOLS} FROM {NS}x2_legs l JOIN {NS}x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key "
            f"AND s.prop=l.prop AND s.line=l.line AND s.side=l.side JOIN {NS}x2_final2_names n ON n.name_key=l.name_key JOIN {NS}x2_final2_props p ON p.prop=l.prop "
            f"JOIN {NS}x2_final2_scores sc ON sc.app={CODE[app]} AND sc.game_date=l.game_date AND sc.nk_id=n.nk_id AND sc.prop_id=p.prop_id AND sc.line=l.line AND sc.side='U' "
            f"WHERE l.app='{app}' AND s.app='{app}' AND l.side='U' AND l.is_alt IS NOT TRUE AND l.line_type IN {lt} AND l.playable IS NOT FALSE AND l.line>0 "
            f"AND l.game_date BETWEEN '{a}' AND '{b}' AND s.game_date BETWEEN '{a}' AND '{b}' AND (l.game_date<'2026-10-01' OR ({ss}))")


SPCOLS = ("game_date d, player_id, game_id, game_id_fix, team_id, opp_team_id, position, age, is_home, team_three_in_4, team_four_in_6, team_g_last7, "
          "opp_rest_days, team_rest_days, opp_three_in_4, venue_alt_ft, prev_alt_ft, travel_km, tz_change, travel_east, opp_travel_km, team_pace_l10, "
          "team_off_rtg_l10, opp_def_rtg_l10, opp_def_rtg_std, opp_pace_l10, opp_pace_std, opp_allow_pts_l10, opp_allow_reb_l10, opp_allow_ast_l10, "
          "opp_allow_fg3m_l10, opp_forced_tov_std, n_prior_games, n_season_games, days_rest, g_last7, g_last14, new_team, min_l1, min_l3, min_l5, min_l10, "
          "min_season_mean, min_season_sd, min_l10_sd, min_trend, role_jump_min, role_up, role_down, started_last, starter_share_l10, usg_l10, usg_trend, "
          "pf_per36_l20, foul_trouble_rate_l20, plus_minus_l10, fga_l10, fg3a_l10, fta_l10, pfd_l10, inj_status_w_tzfix inj, inj_reason_w_tzfix injr, "
          "tm_vac_min_w_tzfix vmin, tm_vac_usg_w_tzfix vusg, tm_vac_reb_w_tzfix vreb, tm_vac_ast_w_tzfix vast, tm_vac_pts_w_tzfix vpts, tm_vac_min_new_w_tzfix vnew, "
          "tm_out_n_w_tzfix outn, tm_q_n_w_tzfix qn, tm_out_rot_n_w_tzfix outrot, opp_out_n_w_tzfix ooutn, opp_vac_min_w_tzfix ovmin, "
          "opp_out_good_def_n_w_tzfix ogooddef, opp_out_def_quality_w_tzfix odefq, team_games_missed_just_before missed, games_since_return gsr, "
          "dvp_points, dvp_rebounds, dvp_assists, dvp_threes_made, dvp_steals, dvp_blocks, dvp_turnovers, pp_points_move, pp_rebounds_move, pp_assists_move, "
          "pp_pra_move, pp_threes_made_move, pp_pts_reb_move, pp_pts_ast_move, pp_reb_ast_move, mkt_points_line, mkt_rebounds_line, mkt_assists_line, "
          "mkt_pra_line, mkt_threes_made_line, mkt_pts_reb_line, mkt_pts_ast_line, mkt_reb_ast_line, mkt_steals_line, mkt_blocks_line, mkt_n_markets, mkt_books_max")
SGCOLS = ("game_date d, game_id, home_team_id, away_team_id, tip_utc::text tip, slate_games, opening_weeks, post_allstar, is_cup, neutral_site, spread_home, "
          "total gtotal, blowout_p15, spread_move, total_move, home_season_game_no, crew_pf_vs_lg, crew_fta_vs_lg, crew_pts_vs_lg, crew_pace_vs_lg, "
          "crew_homew_vs_lg, home_win_pct_std, away_win_pct_std, implied_home, implied_away")
STATS = ["min", "pts", "reb", "ast", "fg3m", "fg3a", "stl", "blk", "tov", "fga", "fgm", "fta", "ftm", "oreb", "dreb", "pf"]
PROPSTAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "steals": ["stl"], "blocks": ["blk"],
            "turnovers": ["tov"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"],
            "stocks": ["stl", "blk"], "fga": ["fga"], "fgm": ["fgm"], "fta": ["fta"], "ftm": ["ftm"], "oreb": ["oreb"], "dreb": ["dreb"],
            "personal_fouls": ["pf"], "threes_attempted": ["fg3a"]}


def merge_pool(lg, st, sc, names, props):
    """same rows as pool_sql used to join in the database, joined here (the database plan for it timed out)."""
    sc = sc.merge(names, on="nk_id").merge(props, on="prop_id")[["d", "nk", "prop", "line", "pw", "pb"]]
    for t in (lg, st, sc):
        t["k"] = num(t.line).round(2)
    x = lg.merge(st.drop(columns=["line"]), on=["d", "nk", "prop", "k"]).merge(sc.drop(columns=["line"]), on=["d", "nk", "prop", "k"])
    return x.drop(columns=["k"])


def load():
    c = SE.conn()
    c.execute("SET statement_timeout='1500s'")
    c.execute("SET max_parallel_workers_per_gather=0")

    def q(sql):
        for i in range(4):
            try:
                d = SE.q(c, sql)
                break
            except Exception as ex:
                if i == 3:
                    raise
                log("retry", i, repr(ex)[:200])
                time.sleep(60 * (i + 1))
        if "d" in d:
            d["d"] = d["d"].astype(str).str[:10]
        return d

    def months(a):
        return [(str(m.start_time.date()), min(str(m.end_time.date()), END)) for m in pd.period_range(a, END[:7], freq="M")]
    names = q(f"SELECT nk_id, name_key nk FROM {NS}x2_final2_names")
    props = q(f"SELECT prop_id, prop FROM {NS}x2_final2_props")
    D = {}
    fliff_all = []
    for app in CODE:
        parts = []
        lo = {"prizepicks": "2024-10", "underdog": "2024-10", "betr": "2025-10", "sleeper": "2026-10", "fliff": "2026-10"}[app]
        lt = "('regular','lower_payout','higher_payout')" if app == "underdog" else "('regular')"
        ss = {"prizepicks": "l.side_status IN (1,2) AND coalesce(l.special,0) IN (0,3)", "underdog": "l.side_status=1 AND l.special=0 AND l.prediction_market IS NOT TRUE",
              "betr": "l.side_status=1 AND coalesce(l.special,0)=0", "sleeper": "coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0",
              "fliff": "coalesce(l.side_status,1)=1 AND coalesce(l.special,0)=0"}[app]
        cols = LEGCOLS.replace("s.status::text st, sc.p_win pw, sc.p_base pb, ", "")
        for a, b in months(lo):
            if a >= "2026-07-01" and b < "2026-10-01":
                continue
            where = f"l.app='{app}' AND l.side='U' AND l.game_date BETWEEN '{a}' AND '{b}'"
            flt = f" AND l.is_alt IS NOT TRUE AND l.line_type IN {lt} AND l.playable IS NOT FALSE AND l.line>0 AND (l.game_date<'2026-10-01' OR ({ss}))"
            lg = q(f"SELECT {cols} FROM {NS}x2_legs l WHERE {where}{flt}")
            if app == "fliff":
                fliff_all.append(q(f"SELECT {cols}, l.side FROM {NS}x2_legs l WHERE {where}"))
            if not len(lg):
                continue
            st = q(f"SELECT game_date d, name_key nk, prop, line::float8 line, status::text st FROM {NS}x2_settle_legs WHERE app='{app}' AND side='U' AND game_date BETWEEN '{a}' AND '{b}'")
            sc = q(f"SELECT game_date d, nk_id, prop_id, line::float8 line, p_win pw, p_base pb FROM {NS}x2_final2_scores WHERE app={CODE[app]} AND side='U' AND game_date BETWEEN '{a}' AND '{b}'")
            x = merge_pool(lg, st, sc, names, props)
            log("month", app, a, len(lg), len(x))
            if len(x):
                parts.append(x)
        D[app] = pd.concat(parts, ignore_index=True)
        D[app] = D[app][~((D[app].d >= "2026-09-01") & (D[app].d < "2026-10-20"))]
        log("pool", app, len(D[app]))
    fs = q(f"SELECT d, rk, name_key nk, prop, line::float8 line, side, mult m, status st, game_id game FROM {NS}x2_fs_picks WHERE variant='A_pub' AND app='fliff' AND rk<=30 AND d<='{END}'")
    fa = pd.concat(fliff_all, ignore_index=True)
    fa["k"] = num(fa.line).round(2)
    keys = fs.assign(k=num(fs.line).round(2))[["d", "nk", "prop", "k", "side"]].drop_duplicates()
    fsl = fa.merge(keys, on=["d", "nk", "prop", "k", "side"]).drop(columns=["k"]).assign(st2="")
    log("fliff published legs", len(fsl))
    # boards: regular lines of every app (cross-app comparison and the PrizePicks discounted-line rule)
    boards, games = [], []
    for app in ("prizepicks", "underdog", "sleeper", "betr", "fliff", "fliff_sb"):
        for a, b in months("2024-10"):
            x = q(f"SELECT game_date d, name_key nk, prop, line::float8 line, side::text side, special, p_mkt FROM {NS}x2_legs WHERE app='{app}' AND game_date BETWEEN '{a}' AND '{b}' "
                  f"AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE")
            if len(x):
                boards.append(x.assign(app=app))
            if app in ("prizepicks", "underdog"):
                games.append(q(f"SELECT DISTINCT game_date d, game_id FROM {NS}x2_legs WHERE app='{app}' AND game_date BETWEEN '{a}' AND '{b}'"))
        log("boards", app)
    B = pd.concat(boards, ignore_index=True)
    sp0 = num(B.special).fillna(0)
    xl = B[(B.side == "U") & (B.line > 0) & sp0.isin([0, 3]) & (B.app != "fliff_sb")][["d", "app", "nk", "prop", "line"]].reset_index(drop=True)
    key = ["d", "nk", "prop"]
    cons = B[(B.app != "prizepicks") & (sp0 == 0) & (B.line > 0)].groupby(key).line.median().rename("c").reset_index()
    pp = B[B.app == "prizepicks"]
    pp = pp.assign(po=np.where(pp.side == "O", num(pp.p_mkt), 1 - num(pp.p_mkt))).groupby(key + ["line"]).po.max().reset_index()
    r = pp.merge(cons, on=key, how="left")
    r["gap"] = (r.line - r.c).abs()
    g = r.groupby(key)
    r["spr"] = g.line.transform("max") - g.line.transform("min")
    r["best"] = g.gap.transform("min")
    disc = r[(r.po >= 0.62) | (r.line - r.c <= -3) | ((r.spr >= 1.5) & (r.gap > r.best + 1e-9) & (r.gap > 1.0))][key + ["line"]].reset_index(drop=True)
    sl = pd.concat(games, ignore_index=True).drop_duplicates()
    slate = {str(k): int(v) for k, v in sl.groupby("d").game_id.nunique().items()}
    del B, boards, pp, r
    sp = q(f"SELECT {SPCOLS} FROM {NS}x2_signals_player WHERE game_date<='{END}'")
    sg = q(f"SELECT {SGCOLS} FROM {NS}x2_signals_game WHERE game_date<='{END}'")
    cols = "player_id, game_id, team_id, game_date d, matchup, " + ", ".join(STATS)
    gl = q(f"SELECT {cols} FROM nba_stats.player_game_log UNION ALL SELECT {cols} FROM nba_stats.player_game_log_postseason")
    log("aux", len(disc), len(fs), len(fsl), len(xl), len(sp), len(sg), len(gl), len(slate))
    return c, D, disc, fs, fsl, xl, sp, sg, gl, slate


# ------------------------------------------------------------------ features
def num(s):
    if not pd.api.types.is_numeric_dtype(s) and not pd.api.types.is_bool_dtype(s):
        s = s.astype(object).replace({"t": 1, "f": 0, "True": 1, "False": 0, True: 1, False: 0})
    return pd.to_numeric(s, errors="coerce").astype(float)


def player_table(sp, sg, gl):
    """one row per (d, pid): schedule, injury, position-vacated, returning, road trip, revenge, last-game stats."""
    sp = sp.copy()
    sp["pid"] = sp.player_id.map(nid)
    sp["gid"] = sp.game_id_fix.where(sp.game_id_fix.notna(), sp.game_id).map(nid)
    sp = sp.drop_duplicates(["d", "pid"])
    sp["pg"] = sp.position.fillna("?").astype(str).str[0]
    mm = num(sp.min_l10).fillna(num(sp.min_season_mean))
    out = (sp.inj == "Out")
    sp["_om"] = np.where(out, mm.fillna(0), 0.0)
    a = sp.groupby(["d", "team_id", "pg"])._om.sum().rename("vac_pos").reset_index()
    sp = sp.merge(a, on=["d", "team_id", "pg"], how="left")
    sp["vac_pos"] = sp.vac_pos - sp._om
    ret = ((num(sp.missed) >= 1) & sp.inj.isin(["Available", "Probable"]) & (mm >= 24)).astype(float)
    sp["_ret"] = ret
    b = sp.groupby(["d", "team_id"])._ret.sum().rename("ret_tm").reset_index()
    sp = sp.merge(b, on=["d", "team_id"], how="left")
    sp["ret_tm"] = sp.ret_tm - sp._ret
    # schedule spots from the game table
    g = sg.copy()
    g["gid"] = g.game_id.map(nid)
    t = pd.concat([g.assign(team=g.home_team_id.map(nid), away=0), g.assign(team=g.away_team_id.map(nid), away=1)])[["d", "gid", "team", "away"]].sort_values(["team", "d"])
    spot, prev, run, home = {}, None, 0, 0
    for r in t.itertuples():
        if r.team != prev:
            prev, run, home, ld = r.team, 0, 0, None
        if ld and (pd.Timestamp(r.d) - pd.Timestamp(ld)).days > 30:
            run, home = 0, 0
        after = int(not r.away and run >= 3)
        run, home = (run + 1, 0) if r.away else (0, home + 1)
        spot[(r.gid, r.team)] = (run, home, after)
        ld = r.d
    k = [spot.get((a_, nid(b_)), (np.nan,) * 3) for a_, b_ in zip(sp.gid, sp.team_id)]
    sp["road_no"], sp["home_no"], sp["first_home"] = [x[0] for x in k], [x[1] for x in k], [x[2] for x in k]
    gg = g.drop_duplicates("gid").drop(columns=["d", "game_id"])
    sp = sp.drop(columns=["game_id"]).merge(gg, on="gid", how="left")
    h = sp.team_id.map(nid) == sp.home_team_id.map(nid)
    sp["home"] = h.astype(float)
    sh = num(sp.spread_home)
    sp["team_spread"] = np.where(h, sh, -sh)
    sp["team_winpct"] = np.where(h, num(sp.home_win_pct_std), num(sp.away_win_pct_std))
    sp["opp_winpct"] = np.where(h, num(sp.away_win_pct_std), num(sp.home_win_pct_std))
    sp["implied_tm"] = np.where(h, num(sp.implied_home), num(sp.implied_away))
    tip = pd.to_datetime(sp.tip, utc=True, errors="coerce").dt.tz_convert("America/New_York")
    sp["tip_hour"] = tip.dt.hour + tip.dt.minute / 60
    # game logs: strictly earlier games only
    gl = gl.copy()
    gl["pid"] = gl.player_id.map(nid)
    for s in STATS:
        gl[s] = num(gl[s])
    gl["oppab"] = gl.matchup.astype(str).str[-3:]
    gl["ab"] = gl.matchup.astype(str).str[:3]
    gl["dt"] = pd.to_datetime(gl.d)
    gl = gl.sort_values(["pid", "dt"]).drop_duplicates(["pid", "d"])
    return sp, gl


def asof_logs(X, gl):
    """per leg: previous game's stats (strictly before), season-to-date prop mean, former-team flag, games back at full minutes."""
    by = {p: g for p, g in gl.groupby("pid")}
    n = len(X)
    out = {k: np.full(n, np.nan) for k in ("last_min", "last_val", "season_mean", "last_pf", "last_fga", "fga3", "revenge", "last_days", "streak_over", "act_min", "prior_vs_opp")}
    seasons = {p: (g.dt.dt.year - (g.dt.dt.month < 8)).values for p, g in by.items()}
    cache = {}
    for i, (pid, d, prop, line, opp) in enumerate(zip(X.pid.values, X.d.values, X["prop"].values, X.line.values, X.opp.values)):
        g = by.get(pid)
        if g is None:
            continue
        c = cache.get(pid)
        if c is None:
            c = cache[pid] = (g.d.values, {s: g[s].values for s in STATS}, g.ab.values, g.oppab.values, seasons[pid])
        ds, V, ab, oab, ssn = c
        j = np.searchsorted(ds, d)
        if j < len(ds) and ds[j] == d:
            out["act_min"][i] = V["min"][j]                  # outcome-side only: used in the losers analysis, never as a signal
        if j == 0:
            continue
        out["last_min"][i], out["last_pf"][i], out["last_fga"][i] = V["min"][j - 1], V["pf"][j - 1], V["fga"][j - 1]
        out["fga3"][i] = np.nanmean(V["fga"][max(0, j - 3):j])
        out["last_days"][i] = (np.datetime64(d) - np.datetime64(ds[j - 1])).astype(int)
        if opp and isinstance(opp, str):
            former = set(ab[:j])
            cur = ab[j - 1]
            out["revenge"][i] = float(opp in former and opp != cur)
            out["prior_vs_opp"][i] = float((oab[:j] == opp).sum())
        cols = PROPSTAT.get(prop)
        if cols:
            v = sum(V[s][:j] for s in cols)
            out["last_val"][i] = v[-1]
            y = int(d[:4]) - (int(d[5:7]) < 8)
            m = ssn[:j] == y
            if m.sum() >= 3:
                out["season_mean"][i] = v[m].mean()
            k = 0
            while k < min(10, len(v)) and v[-1 - k] > line:
                k += 1
            out["streak_over"][i] = k
    for k, v in out.items():
        X[k] = v
    return X


def features(X, sp, gl, xl, app):
    """X: pool rows of one app (all scored Lower legs). adds f_* columns. All as of before the game."""
    X = X.reset_index(drop=True)
    X["pid"] = num(X.pid).fillna(-1).astype(int)
    for k in ("m", "pw", "pb", "p_mkt", "n_books", "p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px", "hr5", "hr10", "hr20", "hr_season",
              "mean10", "sd10", "mean20", "min5", "min10", "gp", "spread", "total", "mins_to_tip", "hm", "line"):
        X[k] = num(X[k])
    X = asof_logs(X, gl)
    n0 = len(X)
    X = X.merge(sp, on=["d", "pid"], how="left", suffixes=("", "_sp"))
    assert len(X) == n0
    # cross-app lines and the player's previous line in this app
    others = xl[xl.app != app]
    a = others.groupby(["d", "nk", "prop"]).line.agg(["median", "max", "min", "count"]).reset_index()
    na = others.groupby(["d", "nk", "prop"]).app.nunique().rename("napps").reset_index()
    X = X.merge(a, on=["d", "nk", "prop"], how="left").merge(na, on=["d", "nk", "prop"], how="left")
    own = xl[xl.app == app].groupby(["nk", "prop", "d"]).line.median().reset_index().sort_values(["nk", "prop", "d"])
    own["prev_line"] = own.groupby(["nk", "prop"]).line.shift(1)
    own["prev_d"] = own.groupby(["nk", "prop"]).d.shift(1)
    X = X.merge(own[["d", "nk", "prop", "prev_line", "prev_d"]], on=["d", "nk", "prop"], how="left")
    assert len(X) == n0
    F = {}
    sd = X.sd10.clip(lower=.5)
    nz = lambda k: num(X[k])
    ct = pd.to_datetime(X.ct, utc=True, errors="coerce").dt.tz_convert("America/New_York")
    dd = pd.to_datetime(X.d)
    stat = X["prop"].map(lambda p: PROPSTAT.get(p, []))

    def bystat(prefix, suffix="", long=True):
        v = np.full(len(X), np.nan)
        full = {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes_made", "stl": "steals", "blk": "blocks", "tov": "turnovers"}
        for p, cols in PROPSTAT.items():
            m = (X["prop"] == p).values
            names = [prefix + (full.get(c, c) if long else c) + suffix for c in cols]
            if m.any() and all(nm in X for nm in names):
                v[m] = sum(num(X[nm]) for nm in names)[m]
        return v

    def bymkt(tmpl):
        v = np.full(len(X), np.nan)
        for p in ("points", "rebounds", "assists", "pra", "threes_made", "pts_reb", "pts_ast", "reb_ast", "steals", "blocks"):
            nm = tmpl % p
            m = (X["prop"] == p).values
            if nm in X and m.any():
                v[m] = num(X[nm])[m]
        return v
    # rest / schedule / travel
    for k in ("days_rest", "g_last7", "g_last14", "team_g_last7", "team_three_in_4", "team_four_in_6", "opp_rest_days", "team_rest_days", "opp_three_in_4",
              "venue_alt_ft", "prev_alt_ft", "travel_km", "tz_change", "travel_east", "opp_travel_km", "road_no", "home_no", "first_home"):
        F[k] = nz(k)
    F["b2b"] = (F["days_rest"] == 0).astype(float).where(F["days_rest"].notna())
    F["rest_adv"] = F["team_rest_days"] - F["opp_rest_days"]
    F["alt_up"] = F["venue_alt_ft"] - F["prev_alt_ft"]
    F["home"] = X.hm
    F["road_b2b"] = ((F["b2b"] == 1) & (X.hm == 0)).astype(float)
    # injury / return
    F["gsr"] = nz("gsr")
    F["missed_before"] = nz("missed")
    F["first_back"] = (F["missed_before"] >= 1).astype(float).where(F["missed_before"].notna())
    F["long_absence"] = (F["missed_before"] >= 5).astype(float).where(F["missed_before"].notna())
    F["own_listed_q"] = X.inj.isin(["Questionable", "Doubtful"]).astype(float)
    F["own_listed_any"] = X.inj.isin(["Questionable", "Doubtful", "Probable", "Available"]).astype(float)
    F["own_restriction_proxy"] = X.injr.isin(["management", "reconditioning", "surgery"]).astype(float)
    for k in ("vmin", "vusg", "vreb", "vast", "vpts", "vnew", "outn", "qn", "outrot", "ooutn", "ovmin", "ogooddef", "odefq", "vac_pos", "ret_tm"):
        F[k] = nz(k)
    # matchup / game
    F["dvp"] = pd.Series(bystat("dvp_"))
    F["opp_allow_prop"] = pd.Series(bystat("opp_allow_", "_l10", long=False))
    for k in ("opp_def_rtg_l10", "opp_def_rtg_std", "opp_pace_l10", "opp_pace_std", "team_pace_l10", "team_off_rtg_l10", "opp_allow_pts_l10",
              "opp_allow_reb_l10", "opp_allow_ast_l10", "opp_allow_fg3m_l10", "opp_forced_tov_std", "gtotal", "blowout_p15", "spread_move", "total_move",
              "team_spread", "implied_tm", "crew_pf_vs_lg", "crew_fta_vs_lg", "crew_pts_vs_lg", "crew_pace_vs_lg", "crew_homew_vs_lg",
              "slate_games", "team_winpct", "opp_winpct", "tip_hour", "home_season_game_no", "opening_weeks", "post_allstar", "is_cup", "neutral_site"):
        F[k] = nz(k)
    F["abs_spread"] = F["team_spread"].abs()
    F["big_fav"] = (F["team_spread"] <= -8).astype(float).where(F["team_spread"].notna())
    F["big_dog"] = (F["team_spread"] >= 8).astype(float).where(F["team_spread"].notna())
    F["total_x_pace"] = F["gtotal"] * F["opp_pace_l10"] / 100
    F["weekday"] = dd.dt.weekday.astype(float)
    F["weekend"] = (dd.dt.weekday >= 5).astype(float)
    F["month"] = dd.dt.month.astype(float)
    F["last2weeks"] = ((dd.dt.month == 4) & (dd.dt.day <= 15)).astype(float)
    F["early_tip"] = (F["tip_hour"] < 18).astype(float).where(F["tip_hour"].notna())
    F["tank_late"] = ((F["home_season_game_no"] > 55) & (F["team_winpct"] < .35)).astype(float)
    F["late_tv_proxy"] = ((F["tip_hour"] >= 21.5) | ((F["tip_hour"] >= 19.4) & dd.dt.weekday.isin([1, 3]))).astype(float)
    # player / role
    for k in ("age", "n_prior_games", "n_season_games", "new_team", "min_l10", "min_season_mean", "min_season_sd", "min_l10_sd", "min_trend",
              "role_jump_min", "role_up", "role_down", "started_last", "starter_share_l10", "usg_l10", "usg_trend", "pf_per36_l20",
              "foul_trouble_rate_l20", "plus_minus_l10", "fga_l10", "fg3a_l10", "fta_l10", "pfd_l10"):
        F[k] = nz(k)
    F["pos_big"] = X.pg.map({"C": 2.0, "F": 1.0, "G": 0.0})
    F["rookie"] = (F["n_prior_games"] < 40).astype(float).where(F["n_prior_games"].notna())
    F["min_cv"] = F["min_l10_sd"] / F["min_l10"].clip(lower=5)
    F["last_min_gap"] = X.last_min - F["min_l10"]
    F["mid_minutes_24_30"] = ((F["min_l10"] >= 24) & (F["min_l10"] < 30)).astype(float).where(F["min_l10"].notna())
    F["star"] = ((F["min_l10"] >= 32) & (F["usg_l10"] >= F["usg_l10"].quantile(.8))).astype(float)
    F["fta_rate"] = F["fta_l10"] / F["fga_l10"].clip(lower=1)
    F["crew_x_fta"] = F["crew_fta_vs_lg"] * F["fta_rate"]
    F["crew_x_fouls"] = F["crew_pf_vs_lg"] * F["pf_per36_l20"]
    F["blowout_x_min"] = F["blowout_p15"] * F["min_l10"]
    F["shot_trend"] = X.fga3 / F["fga_l10"].clip(lower=1)
    F["last_pf"] = X.last_pf
    F["days_since_last"] = X.last_days.clip(upper=30)
    F["revenge"] = X.revenge
    F["n_vs_opp"] = X.prior_vs_opp
    # the line against history (positive = line high = easier Under)
    F["line_vs_mean10"] = (X.line - X.mean10) / sd
    F["line_vs_mean20"] = (X.line - X.mean20) / sd
    F["line_vs_season"] = (X.line - X.season_mean) / sd
    F["mean10_vs_season"] = (X.mean10 - X.season_mean) / sd
    F["last_minus_line"] = (X.last_val - X.line) / sd
    F["streak_over"] = X.streak_over
    F["cv_stat"] = X.sd10 / X.mean10.clip(lower=.5)
    for k in ("hr5", "hr10", "hr20", "hr_season"):
        F[k] = X[k]
    F["hot_over"] = ((X.hr5 <= .2) & (X.hr10 <= .4)).astype(float).where(X.hr10.notna())
    F["line_change"] = ((X.line - X.prev_line) / sd).where((dd - pd.to_datetime(X.prev_d)).dt.days <= 14)
    F["line_level"] = X.line
    F["line_half"] = ((X.line % 1) > .25).astype(float)
    # market / price
    F["line_vs_apps"] = (X.line - X["median"]) / sd
    F["line_is_top"] = (X.line >= X["max"] - 1e-9).astype(float).where(X["max"].notna())
    F["napps"] = X.napps.fillna(0)
    F["apps_spread"] = (X["max"] - X["min"]) / sd
    F["n_books"] = X.n_books.fillna(0)
    bk = X[["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]]
    F["book_disagree"] = bk.std(axis=1).where(bk.notna().sum(axis=1) >= 2)
    F["pin_gap"] = X.p_pin - X.p_mkt
    F["p_mkt_side"] = X.p_mkt                                     # x2_legs prices are of the row's own side
    F["pw_minus_mkt"] = X.pw - X.p_mkt
    F["pw_minus_base"] = X.pw - X.pb
    F["mult"] = X.m
    F["p_win"] = X.pw
    F["mins_to_tip"] = X.mins_to_tip
    F["mkt_line_gap"] = (X.line - pd.Series(bymkt("mkt_%s_line"))) / sd
    F["pp_move"] = pd.Series(bymkt("pp_%s_move")) / sd
    F["combo_prop"] = X["prop"].isin(["pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "fantasy_points"]).astype(float)
    F["period_prop"] = X["prop"].str.contains("_q1|_h1|^1h|^1q").astype(float)
    fam = X["prop"].str.replace("_q1|_h1", "", regex=True)
    codes = {p: float(i) for i, p in enumerate(["points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "steals", "blocks", "stocks", "fantasy_points", "turnovers"])}
    F["prop_family"] = fam.map(codes).fillna(99.0)
    F = pd.DataFrame({"f_" + k: np.asarray(num(pd.Series(v)) if not isinstance(v, pd.Series) else num(v), float) for k, v in F.items()}, index=X.index)
    F = F.replace([np.inf, -np.inf], np.nan)
    keep = ["d", "nk", "pid", "prop", "line", "lt", "m", "team", "game", "st", "pw", "pb", "n_books", "p_mkt", "act_min", "min_l10"]
    return pd.concat([X[keep], F], axis=1)


# ------------------------------------------------------------------ pools
def finish_pool(X, app, name):
    """value, profit, stake; keep top NPOOL per day (one per player). Also trailing-30-day app ROI of the prop (all legs)."""
    be = BE[app]
    pay = X.m / be if be else X.m
    X = X.assign(pay=pay, w=(X.st == "W").astype(float), s=X.st.isin(["W", "L"]).astype(float))
    X["pr"] = np.where(X.st == "W", X.pay - 1, np.where(X.st == "L", -1.0, 0.0))
    if name != "FP":
        X["v"] = X.pw * X.pay - 1
    days = sorted(X.d.unique())
    a = X.groupby(["prop", "d"])[["pr", "s"]].sum().reset_index()
    a["dt"] = pd.to_datetime(a.d)
    tr = []
    for p, g in a.sort_values("dt").groupby("prop"):
        r = g.set_index("dt")[["pr", "s"]].rolling("30D", closed="left").sum()
        tr.append(pd.DataFrame({"prop": p, "d": g.d.values, "t30": np.where(r.s.values >= 100, r.pr.values / np.maximum(r.s.values, 1), np.nan)}))
    X = X.merge(pd.concat(tr), on=["prop", "d"], how="left")
    X = X.sort_values(["d", "v", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    if name != "FP":
        X = X.drop_duplicates(["d", "nk"])
    X = X.groupby("d", sort=False).head(NPOOL).reset_index(drop=True)
    return X


def random_pool(Y, app, name):
    """control: 20 random eligible legs a day (one per player) from every scored leg of the app."""
    rng = np.random.default_rng(99)
    X = Y[["d", "nk", "prop", "line", "m", "team", "game", "st", "lt"]].copy()
    X["v"] = rng.random(len(X))
    X = X.sort_values(["d", "v"], ascending=[True, False], kind="stable").drop_duplicates(["d", "nk"]).groupby("d", sort=False).head(20).reset_index(drop=True)
    be = BE[app]
    pay = X.m.astype(float) / be if be else X.m.astype(float)
    X["pr"] = np.where(X.st == "W", pay - 1, np.where(X.st == "L", -1.0, 0.0))
    X["s"] = X.st.isin(["W", "L"]).astype(float)
    return P(name, X)


# ------------------------------------------------------------------ screening engine
class P:
    def __init__(s, name, X):
        s.name, s.X = name, X
        s.days, s.day = np.unique(X.d.values, return_inverse=True)
        s.D = len(s.days)
        s.start = np.searchsorted(s.day, np.arange(s.D))
        s.v, s.pr, s.st = X.v.values.astype(float), X.pr.values.astype(float), X.s.values.astype(float)
        d = s.days
        if name in LONG:
            s.per = {"dev": d < "2026-02-01", "val": (d >= "2026-02-01") & (d < "2026-07-01"), "test": d >= "2026-10-01"}
        else:
            s.per = {"dev": d < "2026-11-21", "val": d >= "2026-11-21", "test": np.zeros(len(d), bool)}
        s.per.update({"24-25": d < "2025-07-01", "25-26": (d >= "2025-07-01") & (d < "2026-07-01"), "26-27": d >= "2026-10-01"})
        s.per["all"] = np.ones(len(d), bool)
        s.devrow = s.per["dev"][s.day] & (s.st > 0)

    def top(s, N, keep=None, score=None):
        """-> boolean mask of selected rows (N per day)."""
        if score is None:
            if keep is None:
                return np.arange(len(s.day)) - s.start[s.day] < N
            cs = np.cumsum(keep)
            off = cs[s.start] - keep[s.start]
            return keep & (cs - off[s.day] <= N)
        o = np.lexsort((-score, s.day))
        sel = np.zeros(len(s.day), bool)
        sel[o[np.arange(len(o)) - s.start[s.day] < N]] = True
        return sel

    def sums(s, sel):
        i = s.day[sel]
        return np.bincount(i, s.st[sel], s.D), np.bincount(i, s.pr[sel], s.D)


def roi(S, Nn, m):
    a = S[m].sum()
    return Nn[m].sum() / a if a else np.nan


def diffz(a, b, m):
    """ROI(a)-ROI(b) and its day-clustered z (ratio linearisation)."""
    s1, n1, s0, n0 = a[0][m], a[1][m], b[0][m], b[1][m]
    A, B = s1.sum(), s0.sum()
    if A == 0 or B == 0 or len(s1) < 5:
        return np.nan, 0.0, np.nan, np.nan
    r1, r0 = n1.sum() / A, n0.sum() / B
    e = (n1 - r1 * s1) / A - (n0 - r0 * s0) / B
    se = math.sqrt((e ** 2).sum() * len(e) / (len(e) - 1))
    return r1 - r0, ((r1 - r0) / se if se > 1e-12 else 0.0), r1, r0


def boot(a, b, m, B=3000):
    s1, n1 = a[0][m], a[1][m]
    if not len(s1) or s1.sum() == 0:
        return None
    ix = np.random.default_rng(5).integers(0, len(s1), (B, len(s1)))
    t1 = n1[ix].sum(1) / np.maximum(s1[ix].sum(1), 1e-9)
    o = dict(roi=roi(a[0], a[1], m), lo=np.quantile(t1, .025), hi=np.quantile(t1, .975), legs=int(s1.sum()), days=int((s1 > 0).sum()))
    if b is not None:
        s0, n0 = b[0][m], b[1][m]
        t0 = n0[ix].sum(1) / np.maximum(s0[ix].sum(1), 1e-9)
        o.update(diff=o["roi"] - roi(b[0], b[1], m), dlo=np.quantile(t1 - t0, .025), dhi=np.quantile(t1 - t0, .975))
    return o


def cuts_of(x, devmask, q):
    y = x[devmask]
    y = y[np.isfinite(y)]
    if len(y) < max(60, .15 * devmask.sum()):
        return None
    u = np.unique(y)
    if len(u) < 2:
        return None
    if len(u) <= max(q, 3):
        return (u[:-1] + u[1:]) / 2
    c = np.unique(np.quantile(y, np.arange(1, q) / q))
    if len(c) == 1 and c[0] >= u[-1]:
        c = np.array([(u[-2] + u[-1]) / 2])
    elif c[0] <= u[0]:
        c[0] = (u[0] + u[1]) / 2
    return np.unique(c)


def bucket(x, cuts):
    b = np.searchsorted(cuts, x, side="right")
    b[~np.isfinite(x)] = len(cuts) + 1
    return b


def effects(p, b, nb, resid):
    """per bucket: shrunk mean of (profit - day-rank base) on development rows."""
    m = p.devrow
    n = np.bincount(b[m], minlength=nb)
    t = np.bincount(b[m], resid[m], nb)
    return t / (n + 150.0), n


FORMS = ("f3", "f5", "b1", "b3")


def apply_form(p, b, e, n, form, N):
    mind = 30 if p.name not in LONG else 100
    if form[0] == "f":
        ok = n >= mind
        if ok.sum() < 2:
            return None, None
        worst = int(np.where(ok, e, np.inf).argmin())
        return p.top(N, keep=b != worst), worst
    return p.top(N, score=p.v + float(form[1]) * e[b]), None


def resid_of(p):
    m = p.devrow
    return p.pr - (p.pr[m].mean() if m.any() else 0.0)


def screen(p, feats, N=10, perm=None, full=False):
    base = p.sums(p.top(N))
    res = resid_of(p)
    rows = []
    for f in feats:
        x = p.X[f].values.astype(float)
        if perm is not None:
            x = x[perm]
        seen = {}
        for q in (3, 5):
            cuts = cuts_of(x, p.devrow, q)
            if cuts is None:
                continue
            b = bucket(x, cuts)
            e, n = effects(p, b, len(cuts) + 2, res)
            for form in (("f3", "b1", "b3") if q == 3 else ("f5",)):
                sel, worst = apply_form(p, b, e, n, form, N)
                if sel is None:
                    continue
                a = p.sums(sel)
                r = dict(f=f[2:], form=form)
                for k in ("dev", "val") + (("test", "all") if full else ()):
                    d, z, r1, r0 = diffz(a, base, p.per[k])
                    r[k] = d
                    r[k + "_z"] = z
                    if full:
                        r[k + "_roi"] = r1
                if full:
                    r["cuts"] = [float(c) for c in cuts]
                    r["worst"] = worst
                    ok = n > 0
                    r["eff"] = [round(float(v), 3) if o else None for v, o in zip(e, ok)]
                    r["changed"] = float((sel != p.top(N)).sum() / 2 / max(1, p.top(N).sum()))
                rows.append(r)
    return rows


def bh_flags(rows, q=.10):
    pv = np.array([0.5 * math.erfc(r["dev_z"] / math.sqrt(2)) for r in rows])
    o = np.argsort(pv)
    ok = pv[o] <= q * (np.arange(len(pv)) + 1) / len(pv)
    k = np.max(np.flatnonzero(ok)) + 1 if ok.any() else 0
    flag = np.zeros(len(pv), bool)
    flag[o[:k]] = True
    return pv, flag


def passes(r):
    return r["dev"] > 1e-9 and r["val"] > 1e-9


def null_screen(p, feats, N, reps):
    """signal values permuted among the day's pool rows; same learning rules."""
    rng = np.random.default_rng(41)
    npass, nstrong, maxdev, nbh, minboth = [], [], [], [], []
    base = np.arange(len(p.day))
    t = time.time()
    for i in range(reps):
        o = np.lexsort((rng.random(len(p.day)), p.day))
        R = screen(p, feats, N, perm=o)
        npass.append(sum(passes(r) for r in R))
        nstrong.append(sum(passes(r) and r["dev_z"] >= 1 for r in R))
        maxdev.append(max(r["dev"] for r in R))
        minboth.append(max(min(r["dev"], r["val"]) for r in R if np.isfinite(r["val"])))
        nbh.append(int(bh_flags(R)[1].sum()))
        if time.time() - t > 900 and i >= 29:
            break
    return dict(reps=len(npass), pass_mean=np.mean(npass), pass_p95=np.quantile(npass, .95), strong_mean=np.mean(nstrong), strong_p95=np.quantile(nstrong, .95),
                maxdev_med=np.median(maxdev), maxdev_p95=np.quantile(maxdev, .95), minboth_med=np.median(minboth), minboth_p95=np.quantile(minboth, .95),
                bh_mean=np.mean(nbh))


# ------------------------------------------------------------------ rules: buckets learned on one pool, applied to another
def learn(src, f, q):
    """src: list of pools whose development rows are pooled. -> cuts, effects, counts."""
    xs = np.concatenate([p.X[f].values.astype(float)[p.devrow] for p in src])
    rs = np.concatenate([resid_of(p)[p.devrow] for p in src])
    cuts = cuts_of(xs, np.ones(len(xs), bool), q)
    if cuts is None:
        return None
    b = bucket(xs, cuts)
    nb = len(cuts) + 2
    n = np.bincount(b, minlength=nb)
    return cuts, np.bincount(b, rs, nb) / (n + 150.0), n


def additive_score(p, items, w, src=None):
    """items: list of (feature, q). sum of bucket effects (own dev, or src dev) added to value."""
    tot = np.zeros(len(p.day))
    for f, q in items:
        L = learn(src or [p], f, q)
        if L is None:
            continue
        tot += L[1][bucket(p.X[f].values.astype(float), L[0])]
    return p.v + w * tot / max(1.0, math.sqrt(len(items)))


# ------------------------------------------------------------------ walk-forward ridge logistic
def ridge_fit(X, y, lam):
    b = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], lam)
    pen[0] = 1e-6
    pen[1] = 1.0
    b[1] = 1.0
    prior = b.copy()
    for _ in range(12):
        pr = 1 / (1 + np.exp(-np.clip(X @ b, -20, 20)))
        g = X.T @ (pr - y) + pen * (b - prior)
        H = (X * (pr * (1 - pr))[:, None]).T @ X + np.diag(pen)
        step = np.linalg.solve(H, g)
        b -= step
        if np.abs(step).max() < 1e-6:
            break
    return b


def design(p, feats, stats):
    pw = np.clip(p.X.pw.values.astype(float), .01, .99)
    cols = [np.ones(len(pw)), np.log(pw / (1 - pw)), np.log(p.X.m.values.astype(float))]
    for f in feats:
        mu, sd, med = stats[f]
        x = p.X[f].values.astype(float)
        x = np.where(np.isfinite(x), x, med)
        cols.append(np.clip((x - mu) / sd, -3, 3))
    return np.column_stack(cols)


def ridge_scores(p, others, feats, lam):
    """month M fitted on rows of months before M only (own pool plus `others` history). NaN month (too little history) keeps value rank."""
    src = [p] + others
    allx = np.concatenate([np.column_stack([q.X[f].values.astype(float) for f in feats]) for q in src]) if feats else None
    stats = {}
    early = np.concatenate([q.X.d.values < "2025-01-01" for q in src])
    for i, f in enumerate(feats):                              # scaling from the first two months only (or all rows of a one-season app)
        col = allx[early, i] if early.sum() > 500 else allx[:, i]
        col = col[np.isfinite(col)]
        if len(col) < 50:
            col = allx[:, i][np.isfinite(allx[:, i])]
        stats[f] = (col.mean(), col.std() + 1e-9, np.median(col)) if len(col) else (0.0, 1.0, 0.0)
    Z = [design(q, feats, stats) for q in src]
    month = [q.X.d.str[:7].values for q in src]
    own = Z[0]
    score = p.v.copy()
    pay = p.X.pay.values.astype(float)
    for m in sorted(set(month[0])):
        tr = [(z[(mm < m) & (q.st > 0)], q.X.w.values[(mm < m) & (q.st > 0)]) for z, mm, q in zip(Z, month, src)]
        A = np.concatenate([t[0] for t in tr])
        y = np.concatenate([t[1] for t in tr])
        if len(y) < 1500:
            continue
        b = ridge_fit(A, y, lam)
        k = month[0] == m
        score[k] = pay[k] / (1 + np.exp(-own[k] @ b)) - 1
    return score


# ------------------------------------------------------------------ one pool
def evaluate(p, sel, base):
    a = p.sums(sel)
    w = p.X.w.values > 0
    res = {}
    for k in ("dev", "val", "test", "24-25", "25-26", "26-27", "all"):
        v = boot(a, base, p.per[k]) if p.per[k].any() else None
        if v:
            m = sel & p.per[k][p.day] & (p.st > 0)
            v["hit"] = float(w[m].mean()) if m.any() else None
            res[k] = v
    return a, res


def work(name):
    p = G["P"][name]
    feats = [c for c in p.X.columns if c.startswith("f_")]
    out = []

    def emit(section, **r):
        out.append((section, name, json.dumps(S7.clean(r))))
    rows = screen(p, feats, 10, full=True)
    pv, bh = bh_flags(rows)
    for r, x, h in zip(rows, pv, bh):
        emit("screen", p_dev=float(x), bh=bool(h), ok=bool(passes(r)), **r)
    emit("coverage", cov={f[2:]: {k: round(float(np.isfinite(p.X[f].values[p.per[k][p.day]]).mean()), 2) for k in ("dev", "val", "test") if p.per[k].any()} for f in feats})
    nul = null_screen(p, feats, 10, NNULL)
    emit("null", observed_pass=sum(passes(r) for r in rows), observed_strong=sum(passes(r) and r["dev_z"] >= 1 for r in rows),
         observed_maxdev=max(r["dev"] for r in rows), observed_minboth=max(min(r["dev"], r["val"]) for r in rows), observed_bh=int(bh.sum()),
         tested=len(rows), features=len(feats), **nul)
    # survivors: dev and val better, dev z >= 1; one form per feature (best min(dev,val))
    best = {}
    for r in rows:
        if passes(r) and r["dev_z"] >= 1:
            sc = min(r["dev"], r["val"])
            if r["f"] not in best or sc > best[r["f"]][0]:
                best[r["f"]] = (sc, r["form"])
    surv = sorted(best, key=lambda f: -best[f][0])
    emit("survivors", list=[[f, best[f][1], best[f][0]] for f in surv])
    base10, base20 = p.sums(p.top(10)), p.sums(p.top(20))
    rules = {"base": (p.v.copy(), None)}

    def rule_from(form_f, form, src=None):
        q = 5 if form == "f5" else 3
        f = "f_" + form_f
        L = learn(src or [p], f, q)
        if L is None:
            return None
        cuts, e, n = L
        b = bucket(p.X[f].values.astype(float), cuts)
        if form[0] == "f":
            mind = 30 if name not in LONG and not src else 100
            if (n >= mind).sum() < 2:
                return None
            return (p.v.copy(), b != int(np.where(n >= mind, e, np.inf).argmin()))
        return (p.v + float(form[1]) * e[b], None)
    for f in surv[:12]:
        r = rule_from(f, best[f][1])
        if r:
            rules[f"{best[f][1]}:{f}"] = r
    if surv:
        for k, items in (("add_top3", surv[:3]), ("add_top8", surv[:8]), ("add_all", surv)):
            for w in (1.0, 3.0):
                rules[f"{k}_w{int(w)}"] = (additive_score(p, [("f_" + f, 3) for f in items], w), None)
        keep = np.ones(len(p.day), bool)
        for f in surv[:3]:
            r = rule_from(f, "f5")
            if r and r[1] is not None:
                keep &= r[1]
        rules["filter_top3_f5"] = (p.v.copy(), keep)
    # transfer: the survivors of UD and PP (development+validation) learned on their history, applied here
    if name not in ("UD", "PP"):
        src = [G["P"]["UD"], G["P"]["PP"]]
        for f in G["transfer"][:8]:
            for form in ("f5", "b1"):
                r = rule_from(f, form, src)
                if r:
                    rules[f"xfer_{form}:{f}"] = r
        if G["transfer"]:
            for w in (1.0, 3.0):
                rules[f"xfer_add_w{int(w)}"] = (additive_score(p, [("f_" + f, 3) for f in G["transfer"]], w, src), None)
    # walk-forward ridge
    others = [] if name in ("UD", "PP") else [G["P"]["UD"], G["P"]["PP"]]
    nonconst = [f for f in feats if np.nanstd(p.X[f].values.astype(float)) > 1e-9]
    for lam in (100.0, 300.0, 1000.0, 3000.0):
        rules[f"ridge_all_{int(lam)}"] = (ridge_scores(p, others, nonconst, lam), None)
    rules["ridge_rankeronly"] = (ridge_scores(p, others, [], 300.0), None)
    if surv:
        for lam in (100.0, 1000.0):
            rules[f"ridge_surv_{int(lam)}"] = (ridge_scores(p, others, ["f_" + f for f in surv[:15]], lam), None)
    # gates (leg level = filter before the top N; day level = skip the day)
    X = p.X
    for x in (-.02, 0, .03, .06, .10, .15, .20):
        rules[f"gate_minvalue_{x}"] = (p.v.copy(), p.v >= x)
    for k in (1, 3, 5):
        rules[f"gate_books_{k}"] = (p.v.copy(), X.n_books.fillna(0).values >= k)
    rules["gate_has_mkt"] = (p.v.copy(), X.p_mkt.notna().values)
    t30 = X.t30.values.astype(float)
    for x in (0, -.03, -.06, -.10):
        rules[f"gate_prop30d_{x}"] = (p.v.copy(), ~(t30 < x))
    for g in (3, 5, 7, 9):
        sg = X.f_slate_games.values
        rules[f"gate_slate_{g}"] = (p.v.copy(), ~(sg < g))
    mv = np.bincount(p.day[p.top(10)], p.v[p.top(10)], p.D) / np.maximum(np.bincount(p.day[p.top(10)], minlength=p.D), 1)
    nv = np.bincount(p.day, (p.v > 0).astype(float), p.D)
    for q_ in (.2, .4, .6):
        c = np.quantile(mv[p.per["dev"]], q_)
        rules[f"gate_day_meanvalue_q{int(q_*100)}"] = (p.v.copy(), (mv >= c)[p.day])
    for k in (10, 20, 30):
        rules[f"gate_day_npos_{k}"] = (p.v.copy(), (nv >= k)[p.day])
    rnd = G["R"][name]
    for N in (10, 20):
        a = rnd.sums(rnd.top(N))
        for k in ("dev", "val", "test", "24-25", "25-26", "26-27", "all"):
            v = boot(a, None, rnd.per[k]) if rnd.per[k].any() else None
            if v:
                emit("rule", rule="random", N=N, period=k, **v)
    res, sels = {}, {}
    for rn, (score, keep) in rules.items():
        for N, base in ((10, base10), (20, base20)):
            if keep is not None:
                o = np.lexsort((-score, p.day))
                if np.array_equal(o, np.arange(len(o))):
                    sel = p.top(N, keep=keep)
                else:
                    sel = p.top(N, score=np.where(keep, score, -1e9)) & keep
            else:
                sel = p.top(N, score=score)
            a, m = evaluate(p, sel, base)
            for k, v in m.items():
                if v:
                    emit("rule", rule=rn, N=N, period=k, **v)
            if N == 10:
                res[rn] = {k: v for k, v in m.items() if v}
                sels[rn] = (score, keep)
    # choose: largest min(dev, val) paired gain at top 10, both positive
    cand = [(min(v["dev"]["diff"], v["val"]["diff"]), rn) for rn, v in res.items()
            if rn != "base" and v.get("dev") and v.get("val") and v["dev"]["diff"] > 0 and v["val"]["diff"] > 0]
    cand.sort(reverse=True)
    chosen = cand[0][1] if cand else "base"
    fam = {}
    for sc, rn in cand:
        k = "ridge" if rn.startswith("ridge") else "gate" if rn.startswith("gate") else "xfer" if rn.startswith("xfer") else "signal"
        fam.setdefault(k, rn)
    emit("chosen", rule=chosen, families=fam, candidates=len(cand), rules=len(rules))
    # losers in the unsignalled top 10
    top = p.top(10)
    w = X.w.values > 0
    lost = (p.st > 0) & ~w
    extra = (X.act_min.values - X.min_l10.values) >= 4
    for k in ("dev", "val", "test", "all"):
        m = p.per[k][p.day] & top
        if not m.sum():
            continue
        emit("losers_base", period=k, legs=int((p.st[m] > 0).sum()), lost=int(lost[m].sum()), lost_extra4=int((lost & extra)[m].sum()),
             won_extra4_share=float(extra[m & w].mean()) if (m & w).any() else None, lost_extra4_share=float(extra[m & lost].mean()) if (m & lost).any() else None)
    for f in feats:
        x = X[f].values.astype(float)
        r = dict(f=f[2:])
        for k in ("dev", "val", "test"):
            m = p.per[k][p.day] & top & np.isfinite(x) & (p.st > 0)
            if (m & w).sum() < 30 or (m & lost).sum() < 30:
                continue
            sd = x[m].std() + 1e-9
            r[k + "_L"] = (x[m & lost].mean() - x[m & w].mean()) / sd
            if (m & lost & extra).sum() >= 20:
                r[k + "_X"] = (x[m & lost & extra].mean() - x[m & w].mean()) / sd
        if len(r) > 1:
            emit("losers", **r)
    final = {}
    for rn in dict.fromkeys(["base", chosen] + list(fam.values()) + ["ridge_all_1000"]):
        score, keep = sels[rn]
        final[rn] = (score, keep)
    log("done", name, "chosen", chosen, "cands", len(cand))
    return name, out, final, chosen, surv


# ------------------------------------------------------------------ slips
def leg_pool(p, score, keep, app):
    """-> {day: [Leg] best first} under a rule (kept legs only)."""
    o = np.lexsort((-score, p.day))
    X = p.X
    cols = [X[k].values for k in ("d", "nk", "prop", "line", "m", "team", "game", "st")]
    out, seen = {}, set()
    for i in o:
        if keep is not None and not keep[i]:
            continue
        d, nk, prop, line, m, team, game, st = (c[i] for c in cols)
        if (d, nk) in seen:
            continue
        seen.add((d, nk))
        out.setdefault(d, []).append(S7.Leg(app, d, nk, prop, line, "U", m, team if isinstance(team, str) else "", "" if game != game or game is None else str(game), st))
    return out


STRUCTS = {"underdog": [("standard", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)],
           "prizepicks": [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)],
           "betr": [("perfect", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)],
           "sleeper": [("max", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)],
           "fliff": [("max", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)]}


def slip_job(job):
    name, structure, k, N = job
    app = POOLS[name]
    slate = G["slate"]
    out, daily = [], {}
    for rn, pool in G["legs"][name].items():
        days = sorted(d for d in slate if d in pool)
        try:
            sd = S7.SetDef("x", N, k, structure, app)
            names, Z, _, _ = S7.run([("x", sd)], {"x": pool}, slate, GS, days, keep_slips=False)
            res = {}
            da = np.array(days)
            one = np.array([slate.get(d, 0) <= 1 for d in days])
            for e in (("today", "paid") if app == "underdog" else ("today",)):
                S_, N_, C, W = (Z[e][x].sum(0) for x in "SNCW")
                for per, a, b in S7.PER + [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("fl_dev", "2026-10-01", "2026-11-20"), ("fl_val", "2026-11-21", "2027-06-30")]:
                    m = (da >= a) & (da <= b)
                    if not m.any() or not (S_[:, m] > 0).any():
                        continue
                    r = S7.summarize(da[m], one[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
                    if r:
                        res[(e, per)] = r
                if e == "today":
                    daily[rn] = (days, S_.mean(0), N_.mean(0))
            for (e, per), r in res.items():
                out.append(("slip", name, json.dumps(S7.clean(dict(rule=rn, structure=structure, k=k, N=N, era=e, period=per, **r)))))
        except Exception as ex:                                  # a structure the app does not offer
            out.append(("slip_err", name, json.dumps(dict(rule=rn, structure=structure, k=k, err=repr(ex)[:200]))))
    if "base" in daily:
        d0, s0, n0 = daily["base"]
        for rn, (d1, s1, n1) in daily.items():
            if rn == "base":
                continue
            ds = sorted(set(d0) | set(d1))
            ix = {d: i for i, d in enumerate(ds)}
            A = np.zeros((2, len(ds)))
            B = np.zeros((2, len(ds)))
            for d, s, n in zip(d1, s1, n1):
                A[:, ix[d]] = s, n
            for d, s, n in zip(d0, s0, n0):
                B[:, ix[d]] = s, n
            da = np.array(ds)
            for per, a, b in (("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
                              ("fl_dev", "2026-10-01", "2026-11-20"), ("fl_val", "2026-11-21", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")):
                m = (da >= a) & (da <= b)
                v = boot((A[0], A[1]), (B[0], B[1]), m) if m.sum() >= 5 else None
                if v:
                    out.append(("slip_paired", name, json.dumps(S7.clean(dict(rule=rn, structure=structure, k=k, N=N, period=per, diff=v["diff"], dlo=v["dlo"], dhi=v["dhi"])))))
    return out


# ------------------------------------------------------------------ main
def build_pools(D, disc, fs, fsl, xl, sp, sg, gl):
    sp, gl = player_table(sp, sg, gl)
    log("player table", len(sp))
    P_ = {}
    dk = set(zip(disc.d, disc.nk, disc["prop"], disc.line.astype(float).round(2)))
    for name, app in POOLS.items():
        if name == "FP":
            X = fsl.drop(columns=["st2"]).drop_duplicates(["d", "nk", "prop", "line", "side"])
            f = fs.drop_duplicates(["d", "nk", "prop", "line", "side"])
            f = f[f.st.isin(["W", "L", "T", "V"])]
            X = X.drop(columns=["m", "game"]).merge(f, on=["d", "nk", "prop", "line", "side"], how="inner").assign(pw=np.nan, pb=np.nan)
            X = X[(X.side == "U")]
        else:
            X = D[app]
            if app == "prizepicks":
                bad = np.fromiter(((a, b, c, round(float(e), 2)) in dk for a, b, c, e in zip(X.d, X.nk, X["prop"], X.line)), bool, len(X))
                X = X[~bad]
                if name == "PP":
                    X = X[(X.line.astype(float) % 1) > .25]
        X = X[X.st.isin(["W", "L", "T", "V"])].sort_values(["d", "nk", "prop", "line", "lt"], kind="stable")
        Y = features(X, sp, gl, xl, app)
        if name == "FP":                                        # published ranking: value = minus rank, scaled to the value range
            rk = X.reset_index(drop=True).rk.astype(float)
            Y["v"] = (31 - rk.values) * .005
            Y["pw"] = .55
            Y["pb"] = .55
        P_[name] = P(name, finish_pool(Y, app, name))
        G.setdefault("R", {})[name] = random_pool(Y, app, name)
        log("features", name, len(Y), "pool", len(P_[name].X), "days", P_[name].D)
    return P_


def main(loaded=None):
    conn, D, disc, fs, fsl, xl, sp, sg, gl, slate = loaded or load()
    G["slate"] = slate
    G["P"] = build_pools(D, disc, fs, fsl, xl, sp, sg, gl)
    ctx = mp.get_context("fork")
    nw = min(4, os.cpu_count() or 1)
    G["transfer"] = []
    with ctx.Pool(nw) as pool:
        R = pool.map(work, ["UD", "PP"], chunksize=1)
    OUT = []
    finals, survs = {}, {}
    for name, out, final, chosen, surv in R:
        OUT += out
        finals[name], survs[name] = final, surv
    # transfer list: survivors in both UD and PP first, then each one's best
    a, b = survs["UD"], survs["PP"]
    tr = [f for f in a if f in b] + [x for pair in zip(a, b) for x in pair] + a + b
    G["transfer"] = list(dict.fromkeys(tr))[:12]
    OUT.append(("transfer", "all", json.dumps(G["transfer"])))
    with ctx.Pool(nw) as pool:
        R = pool.map(work, ["PPW", "BE", "SL", "FL", "FP"], chunksize=1)
    for name, out, final, chosen, surv in R:
        OUT += out
        finals[name], survs[name] = final, surv
    G["legs"] = {n: {rn: leg_pool(G["P"][n], s, k, POOLS[n]) for rn, (s, k) in f.items()} for n, f in finals.items()}
    # reliability of leg-level numbers: how often do the pool's top 10 use one game
    for n, p in G["P"].items():
        t = p.X[p.top(10)]
        OUT.append(("pool", n, json.dumps(S7.clean(dict(rows=len(p.X), days=p.D, first=p.days[0], last=p.days[-1], top10_legs=len(t),
                   props=t["prop"].value_counts().head(8).to_dict(), mean_m=float(t.m.mean()), mean_line=float(t.line.mean()))))))
        h = p.X[p.top(10) & (p.X.d.values >= "2026-12-01")].head(3)
        OUT.append(("spot", n, json.dumps(S7.clean(dict(legs=[[r.d, r.nk, r.prop, r.line, r.m, r.st, r.act_min] for r in h.itertuples()])))))
    for n in POOLS:
        G["legs"][n]["random"] = leg_pool(G["R"][n], G["R"][n].v, None, POOLS[n])
    jobs = [(n, s, k, N) for n in POOLS for s, k in STRUCTS[POOLS[n]] for N in (10, 20)]
    log("slip jobs", len(jobs))
    with ctx.Pool(nw) as pool:
        for i, out in enumerate(pool.imap_unordered(slip_job, jobs, chunksize=1)):
            OUT += out
            if i % 30 == 0:
                log("slips", i)
                save(conn, OUT)
    save(conn, OUT)
    log("DONE rows", len(OUT))
    return OUT


def save(conn, OUT):
    if conn is None:
        return
    with conn.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {NS}x2_sig8_out")
        cur.execute(f"CREATE TABLE {NS}x2_sig8_out (id serial, section text, pool text, data jsonb)")
        with cur.copy(f"COPY {NS}x2_sig8_out (section, pool, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row((r[0], r[1], r[2].replace("NaN", "null").replace("Infinity", "null")))


# ------------------------------------------------------------------ stage WF: one-season apps, signals chosen on EARLIER days only, with a shuffle null
import copy
NWF = int(os.environ.get("NWF", "100"))


def setcut(p, a, b):
    """development = days before a; evaluation = days a..b."""
    p.per = dict(p.per, dev=p.days < a, val=(p.days >= a) & (p.days <= b))
    p.devrow = p.per["dev"][p.day] & (p.st > 0)


def pick_rules(p, feats):
    """survivors by development rows only -> {rule: selected-row mask at 10 a day}."""
    best = {}
    for r in screen(p, feats, 10):
        if r["dev"] > 1e-9 and r["dev_z"] >= 1 and (r["f"] not in best or r["dev_z"] > best[r["f"]][0]):
            best[r["f"]] = (r["dev_z"], r["form"])
    surv = sorted(best, key=lambda f: -best[f][0])
    sels = {}
    base = p.top(10)
    for k, n in (("top3", 3), ("top8", 8), ("all", 999)):
        for w in (1.0, 3.0):
            sels[f"add_{k}_w{int(w)}"] = p.top(10, score=additive_score(p, [("f_" + f, 3) for f in surv[:n]], w)) if surv else base
    sels["single1"] = base
    if surv:
        f, form = "f_" + surv[0], best[surv[0]][1]
        L = learn([p], f, 5 if form == "f5" else 3)
        if L:
            s, _ = apply_form(p, bucket(p.X[f].values.astype(float), L[0]), L[1], L[2], form, 10)
            if s is not None:
                sels["single1"] = s
    return sels, surv


def wf_run(p, feats, splits):
    """splits: [(first eval day, last eval day)] -> {rule: mask over all evaluation days}, survivors per split."""
    masks, survs = {}, []
    for a, b in splits:
        setcut(p, a, b)
        sels, surv = pick_rules(p, feats)
        m = p.per["val"][p.day]
        for rn, s in sels.items():
            masks.setdefault(rn, np.zeros(len(p.day), bool))
            masks[rn] |= s & m
        survs.append(surv[:8])
    return masks, survs


def wf_eval(p, base, masks, days_mask):
    out = {}
    for rn, s in masks.items():
        a = p.sums(s)
        v = boot(a, base, days_mask)
        if v:
            v["hit"] = float((p.X.w.values > 0)[s & (p.st > 0)].mean())
            out[rn] = v
    return out


def wf_app(name):
    p = G["P"][name]
    feats = [c for c in p.X.columns if c.startswith("f_")]
    d = p.days
    splits = {"static": [("2026-11-21", d[-1])], "weekly": [(d[i], d[min(i + 6, len(d) - 1)]) for i in range(21, len(d), 7)]}
    out = []
    base = p.sums(p.top(10))
    rng = np.random.default_rng(17)
    for kind, sp_ in splits.items():
        first = sp_[0][0]
        dm = d >= first
        masks, survs = wf_run(copy.copy(p), feats, sp_)
        obs = wf_eval(p, base, masks, dm)
        null = []
        t = time.time()
        for i in range(NWF):
            o = np.lexsort((rng.random(len(p.day)), p.day))
            q = copy.copy(p)
            X = p.X.copy()
            X[feats] = X[feats].values[o]
            q.X = X
            nm, _ = wf_run(q, feats, sp_)
            null.append({rn: v["diff"] for rn, v in wf_eval(p, base, nm, dm).items()})
            if time.time() - t > 1500 and i >= 19:
                break
        maxn = np.array([max(x.values()) for x in null])
        for rn, v in obs.items():
            xs = np.array([x.get(rn, 0.0) for x in null])
            out.append(("wf", name, json.dumps(S7.clean(dict(kind=kind, rule=rn, first=first, reps=len(null), null_mean=xs.mean(), null_p95=np.quantile(xs, .95),
                        p=(1 + (xs >= v["diff"]).sum()) / (1 + len(xs)), p_family=(1 + (maxn >= v["diff"]).sum()) / (1 + len(maxn)), **v)))))
        b = boot(base, None, dm)
        out.append(("wf", name, json.dumps(S7.clean(dict(kind=kind, rule="base", first=first, **b)))))
        out.append(("wf_surv", name, json.dumps(dict(kind=kind, surv=survs))))
        log("wf", name, kind, "reps", len(null))
        # slips on the evaluation days only
        app = POOLS[name]
        legs = {"base": leg_pool(p, p.v, p.top(10) & dm[p.day], app)}
        legs.update({rn: leg_pool(p, p.v, s, app) for rn, s in masks.items() if rn in ("add_top3_w1", "add_top8_w3", "single1")})
        sts = [("max", 2), ("max", 3), ("max", 4)] + ([("flex", 3)] if app == "sleeper" else [])
        for st, k in sts:
            daily = {}
            for rn, pool in legs.items():
                days = sorted(x for x in G["slate"] if x in pool)
                try:
                    _, Z, _, _ = S7.run([("x", S7.SetDef("x", 10, k, st, app))], {"x": pool}, G["slate"], GS, days, keep_slips=False)
                except Exception as ex:
                    out.append(("wf_err", name, json.dumps(dict(rule=rn, k=k, err=repr(ex)[:200]))))
                    continue
                S_, N_, C, W = (Z["today"][x].sum(0) for x in "SNCW")
                da = np.array(days)
                one = np.array([G["slate"].get(x, 0) <= 1 for x in days])
                r = S7.summarize(da, one, S_, N_, C, W)
                daily[rn] = dict(zip(days, zip(S_.mean(0), N_.mean(0))))
                if r:
                    out.append(("wf_slip", name, json.dumps(S7.clean(dict(kind=kind, rule=rn, structure=st, k=k, **r)))))
            for rn in daily:
                if rn == "base" or "base" not in daily:
                    continue
                ds = sorted(set(daily[rn]) | set(daily["base"]))
                A = np.array([daily[rn].get(x, (0, 0)) for x in ds]).T
                B = np.array([daily["base"].get(x, (0, 0)) for x in ds]).T
                v = boot((A[0], A[1]), (B[0], B[1]), np.ones(len(ds), bool))
                if v:
                    out.append(("wf_paired", name, json.dumps(S7.clean(dict(kind=kind, rule=rn, structure=st, k=k, diff=v["diff"], dlo=v["dlo"], dhi=v["dhi"])))))
    return out


def main_wf(loaded=None):
    global POOLS
    POOLS = {k: POOLS[k] for k in ("SL", "FL", "FP")}
    conn, D, disc, fs, fsl, xl, sp, sg, gl, slate = loaded or load()
    G["slate"] = slate
    G["P"] = build_pools(D, disc, fs, fsl, xl, sp, sg, gl)
    with mp.get_context("fork").Pool(min(3, os.cpu_count() or 1)) as pool:
        OUT = [r for out in pool.map(wf_app, ["SL", "FL", "FP"], chunksize=1) for r in out]
    if conn is not None:
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {NS}x2_sig8_wf")
            cur.execute(f"CREATE TABLE {NS}x2_sig8_wf (id serial, section text, pool text, data jsonb)")
            with cur.copy(f"COPY {NS}x2_sig8_wf (section, pool, data) FROM STDIN") as cp:
                for r in OUT:
                    cp.write_row((r[0], r[1], r[2].replace("NaN", "null").replace("Infinity", "null")))
    log("DONE wf rows", len(OUT))
    return OUT


if __name__ == "__main__":
    main_wf() if os.environ.get("STAGE", "wf") == "wf" else main()
