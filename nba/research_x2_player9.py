#!/usr/bin/env python3
"""X2 PLAYER9: where the model is right - player, team, role, context, predictability and projection-error profiles, walk-forward.
Every score uses only legs/games dated strictly before the slate date. Tested as standalone selector, re-rank, filter and tie-break on
p_win, p_win x multiplier, p_mkt (all apps, both sides) and on the elected sets (slate7/slate8 pools), then as slips with official
settlement. Read-only on everything except nba_research.x2_player9_out. Run: nba-research-run.yml script=research_x2_player9.py
env NNULL=30 (permutations), STAGE=all|sample."""
import json, math, os, sys, time, warnings
import multiprocessing as mp
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402
import research_x2_slate8 as L8  # noqa: E402
import research_x2_settle as SE  # noqa: E402
warnings.filterwarnings("ignore")

NS = "nba_research."
END = "2026-12-26"
NNULL = int(os.environ.get("NNULL", "30"))
STAGE = os.environ.get("STAGE", "all")
T0 = time.time()
G = {}
APPS = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}
BE = {"prizepicks": .5503, "underdog": math.sqrt(1 / 3.5), "betr": .55, "sleeper": None, "fliff": None}
FAM = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3", "pra": "combo", "pts_reb": "combo", "pts_ast": "combo",
       "reb_ast": "combo", "steals": "def", "blocks": "def", "stocks": "def", "turnovers": "oth", "fantasy_score": "fs", "fantasy_points": "fs"}
PSTAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "steals": ["stl"], "blocks": ["blk"],
         "turnovers": ["tov"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"],
         "stocks": ["stl", "blk"]}
PIDX = {"points": 0, "rebounds": 1, "assists": 2, "threes_made": 3, "steals": 5, "blocks": 6, "turnovers": 7, "pra": 18, "pts_reb": 19,
        "pts_ast": 20, "reb_ast": 21, "stocks": 22}
SPC = ("game_date d, player_id pid, team_id, opp_team_id, position, age, n_prior_games, days_rest, team_three_in_4, venue_alt_ft, travel_km, tz_change, "
       "team_rest_days, opp_rest_days, team_season_game_no gno, opp_pace_l10, is_home ih, min_l10, min_l10_sd, min_season_mean, min_trend, role_up, role_down, "
       "starter_share_l10, usg_l10, pf_per36_l20, fga_l10, fg3a_l10, new_team, games_with_team_season gwt, games_since_return gsr, "
       "team_games_missed_just_before missed, inj_reason_w_tzfix injr, dvp_points, dvp_rebounds, dvp_assists, dvp_threes_made")
SGC = "game_date d, game_id, home_team_id, away_team_id, spread_home, total gtotal, blowout_p15, slate_games, home_win_pct_std hw, away_win_pct_std aw, tip_utc::text tip"


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)



def nid(s):
    return pd.to_numeric(s.astype(str).str.replace("nba_", "", regex=False).str.split(".").str[0], errors="coerce").fillna(-1).astype(np.int64)


def num(s):
    if s.dtype == object or str(s.dtype) in ("str", "string", "bool"):
        s = s.astype(object).replace({"t": 1, "f": 0, True: 1, False: 0})
    return pd.to_numeric(s, errors="coerce").astype(float)


# ------------------------------------------------------------------ load
def months(a, b=END):
    out = []
    for m in pd.period_range(a, b[:7], freq="M"):
        x, y = str(m.start_time.date()), min(str(m.end_time.date()), b)
        if not ("2026-07-01" <= x < "2026-10-01"):
            out.append((x, y))
    return out


def q(c, sql):
    for i in range(4):
        try:
            d = SE.q(c, sql)
            if "d" in d:
                d["d"] = d["d"].astype(str).str[:10]
            return d
        except Exception as ex:
            if i == 3:
                raise
            log("retry", i, repr(ex)[:200])
            time.sleep(90 * (i + 1))


def load(c):
    names = q(c, f"SELECT nk_id, name_key nk FROM {NS}x2_final2_names")
    props = q(c, f"SELECT prop_id, prop FROM {NS}x2_final2_props")
    LG = []
    for app, code in APPS.items():
        lo = {"prizepicks": "2024-10-01", "underdog": "2024-10-01", "betr": "2025-10-01", "sleeper": "2026-10-01", "fliff": "2026-10-01"}[app]
        if STAGE == "sample":
            lo = "2026-12-01"
        lt = "('regular','lower_payout','higher_payout')" if app == "underdog" else "('regular')"
        n0 = 0
        for a, b in months(lo):
            w = f"app='{app}' AND game_date BETWEEN '{a}' AND '{b}'"
            lg = q(c, f"SELECT game_date d, name_key nk, player_id pid, prop, line::float8 line, side::text side, coalesce(mult,1) m, team, opp, game_id game, "
                      f"p_mkt, stat_actual act, sd10, side_status ss, special sp, prediction_market pm, defect FROM {NS}x2_legs WHERE {w} AND line_type IN {lt} "
                      f"AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND line>0")
            if not len(lg):
                continue
            st = q(c, f"SELECT game_date d, name_key nk, prop, line::float8 line, side::text side, coalesce(combo_status,status)::text st FROM {NS}x2_settle_legs WHERE {w}")
            sc = q(c, f"SELECT game_date d, nk_id, prop_id, line::float8 line, side::text side, p_win pw FROM {NS}x2_final2_scores "
                      f"WHERE app={code} AND game_date BETWEEN '{a}' AND '{b}'")
            sc = sc.merge(names, on="nk_id").merge(props, on="prop_id")[["d", "nk", "prop", "line", "side", "pw"]]
            for t in (lg, st, sc):
                t["k"] = num(t.line).round(2)
                t["side"] = t.side.astype(str).str.strip()
            x = lg.merge(st.drop(columns=["line"]), on=["d", "nk", "prop", "k", "side"]).merge(sc.drop(columns=["line"]), on=["d", "nk", "prop", "k", "side"], how="left")
            x = x.drop(columns=["k"])
            x = x[x.st.isin(["W", "L", "T", "V"])]
            new = x.d >= "2026-10-01"
            ss, sp = num(x.ss).fillna(1), num(x.sp).fillna(0)
            if app == "prizepicks":
                ok = ~new | (ss.isin([1, 2]) & sp.isin([0, 3]))
            elif app in ("underdog", "betr"):
                ok = ~new | ((ss == 1) & (sp == 0) & ((app == "betr") | (num(x.pm).fillna(0) != 1)))
            else:
                ok = (ss == 1) & (sp == 0)
            x["ok"] = ok & (num(x.defect).fillna(0) == 0)
            x["app"] = app
            n0 += len(x)
            LG.append(x[["app", "d", "nk", "pid", "prop", "line", "side", "m", "team", "opp", "game", "st", "pw", "p_mkt", "act", "sd10", "ok"]])
        log("legs", app, n0)
    L = pd.concat(LG, ignore_index=True)
    for k in ("line", "m", "pw", "p_mkt", "act", "sd10"):
        L[k] = num(L[k]).astype(np.float32 if k != "line" else float)
    L["pid"] = num(L.pid).fillna(-1).astype(np.int64)
    sp = q(c, f"SELECT {SPC} FROM {NS}x2_signals_player WHERE game_date<='{END}'")
    sg = q(c, f"SELECT {SGC} FROM {NS}x2_signals_game WHERE game_date<='{END}'")
    cols = "player_id pid, team_id, game_date d, min, pts, reb, ast, fg3m, fg3a, fga, stl, blk, tov"
    gl = q(c, f"SELECT {cols} FROM nba_stats.player_game_log UNION ALL SELECT {cols} FROM nba_stats.player_game_log_postseason")
    pj = []
    sel = ", ".join(f"mean[{i+1}] p_{p}" for p, i in PIDX.items())
    for a, b in months("2024-10-01" if STAGE != "sample" else "2026-12-01"):
        pj.append(q(c, f"SELECT game_date d, player_id pid, exp_min, {sel} FROM {NS}x2_baseline_v2_rows WHERE layer='D' AND game_date BETWEEN '{a}' AND '{b}'"))
    pj = pd.concat(pj, ignore_index=True)
    log("aux", len(sp), len(sg), len(gl), len(pj))
    return L, sp, sg, gl, pj


# ------------------------------------------------------------------ tables
def prep(L, sp, sg, gl, pj):
    """player-day attributes (cat: archetype/context bins), history rows H, game-log arrays."""
    sp = sp.copy()
    sp["pid"] = nid(sp.pid)
    sp = sp.drop_duplicates(["d", "pid"])
    for k in sp.columns.difference(["d", "pid", "position", "injr", "team_id", "opp_team_id"]):
        sp[k] = num(sp[k])
    sg = sg.copy()
    h = sg.assign(team_id=sg.home_team_id, away=0)
    a = sg.assign(team_id=sg.away_team_id, away=1)
    t = pd.concat([h, a], ignore_index=True)
    t["team_id"] = nid(t.team_id)
    sh = num(t.spread_home)
    t["spread"] = np.where(t.away == 0, sh, -sh)
    t["winpct"] = np.where(t.away == 0, num(t.hw), num(t.aw))
    tip = pd.to_datetime(t.tip, utc=True, errors="coerce", format="mixed").dt.tz_convert("America/New_York")
    t["tiph"] = tip.dt.hour + tip.dt.minute / 60
    t = t[["d", "team_id", "spread", "winpct", "gtotal", "blowout_p15", "slate_games", "tiph"]].drop_duplicates(["d", "team_id"])
    sp["team_id"] = nid(sp.team_id)
    sp = sp.merge(t, on=["d", "team_id"], how="left")
    dd = pd.to_datetime(sp.d)
    C = {}

    def cut(v, edges, lab="x"):
        v = num(v) if not isinstance(v, np.ndarray) else pd.Series(v, index=sp.index)
        r = np.searchsorted(np.array(edges, float), v.values, side="right").astype(float)
        r[v.isna().values] = -1
        return r.astype(np.int16)

    C["mintier"] = cut(sp.min_l10, [20, 28, 33])
    cv = sp.min_l10_sd / sp.min_l10.clip(lower=5)
    C["minvol"] = cut(cv, [.12, .22])
    C["usg"] = cut(sp.usg_l10, list(sp.usg_l10.quantile([.33, .66, .85])))
    C["starter"] = cut(sp.starter_share_l10, [.2, .8])
    C["age"] = cut(sp.age, [23.5, 27.5, 31.5])
    C["exper"] = cut(sp.n_prior_games, [60, 160, 320])
    C["pos"] = pd.Categorical(sp.position.fillna("?").astype(str).str[0], categories=["G", "F", "C"]).codes.astype(np.int16)
    C["three"] = cut(sp.fg3a_l10 / sp.fga_l10.clip(lower=1), [.3, .45, .6])
    C["foul"] = cut(sp.pf_per36_l20, [2.5, 3.5, 4.5])
    C["role"] = (np.where(sp.role_up == 1, 1, np.where(sp.role_down == 1, 2, 0))).astype(np.int16)
    C["mintrend"] = cut(sp.min_trend, [-3, 3])
    C["traded"] = ((sp.new_team == 1) & (sp.gwt <= 15)).astype(np.int16).values
    C["return"] = np.where(sp.missed >= 1, np.where(sp.missed >= 5, 2, 1), np.where(sp.gsr <= 3, 3, 0)).astype(np.int16)
    C["restrict"] = sp.injr.isin(["management", "reconditioning", "surgery"]).astype(np.int16).values
    C["b2b"] = cut(sp.days_rest, [.5, 1.5, 2.5])
    C["in4"] = cut(sp.team_three_in_4, [.5])
    C["restadv"] = cut(sp.team_rest_days - sp.opp_rest_days, [-.5, .5])
    C["alt"] = cut(sp.venue_alt_ft, [3000])
    C["travel"] = cut(sp.travel_km, [1, 800, 2000])
    C["tz"] = cut(sp.tz_change.abs(), [.5, 1.5])
    C["home"] = cut(sp.ih, [.5])
    C["spread"] = cut(sp.spread, [-9, -4, 0, 4, 9])
    C["total"] = cut(sp.gtotal, [221, 229, 237])
    C["blow"] = cut(sp.blowout_p15, list(sp.blowout_p15.quantile([.33, .66])))
    C["pace"] = cut(sp.opp_pace_l10, list(sp.opp_pace_l10.quantile([.33, .66])))
    C["dvpp"] = cut(sp.dvp_points, list(sp.dvp_points.quantile([.33, .66])))
    C["dvpr"] = cut(sp.dvp_rebounds, list(sp.dvp_rebounds.quantile([.33, .66])))
    C["dvpa"] = cut(sp.dvp_assists, list(sp.dvp_assists.quantile([.33, .66])))
    C["slate"] = cut(sp.slate_games, [3.5, 6.5, 9.5])
    C["wday"] = dd.dt.weekday.values.astype(np.int16)
    C["month"] = dd.dt.month.values.astype(np.int16)
    md = dd.dt.month * 100 + dd.dt.day
    C["phase"] = np.select([sp.gno <= 10, md.between(115, 205), md.between(206, 228), md.between(301, 315), md.between(316, 430)], [1, 2, 3, 4, 5], 0).astype(np.int16)
    C["tank"] = ((sp.gno > 50) & (sp.winpct < .35)).astype(np.int16).values
    C["elite"] = ((sp.gno > 50) & (sp.winpct > .65)).astype(np.int16).values
    C["tip"] = cut(sp.tiph, [17, 19.4, 21.4])
    att = pd.concat([sp[["d", "pid"]].reset_index(drop=True), pd.DataFrame(C)], axis=1)
    # game logs
    gl = gl.copy()
    gl["pid"] = nid(gl.pid)
    gl["team_id"] = nid(gl.team_id)
    for k in ("min", "pts", "reb", "ast", "fg3m", "fg3a", "fga", "stl", "blk", "tov"):
        gl[k] = num(gl[k])
    gl = gl.sort_values(["pid", "d"]).drop_duplicates(["pid", "d"])
    # team rotation stability: sd of each rotation player's minutes over his last 10 games, averaged over the team's last game rotation
    g = gl.groupby("pid")["min"]
    gl["msd"] = g.transform(lambda s: s.rolling(10, min_periods=4).std())
    gl["mav"] = g.transform(lambda s: s.rolling(10, min_periods=4).mean())
    r = gl[gl.mav >= 18].groupby(["team_id", "d"]).msd.mean().reset_index().sort_values(["team_id", "d"])
    r["rot"] = r.groupby("team_id").msd.transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    att = att.merge(sp[["d", "pid", "team_id"]], on=["d", "pid"], how="left").merge(r[["team_id", "d", "rot"]], on=["team_id", "d"], how="left").drop(columns=["team_id"])
    GL = {}
    for pid, x in gl.groupby("pid"):
        GL[pid] = (x.d.values.astype("U10"), {k: x[k].values.astype(float) for k in ("min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov")})
    # projections (stored x1 or x1000)
    pj = pj.copy()
    pj["pid"] = nid(pj.pid)
    pj = pj.drop_duplicates(["d", "pid"])
    pm = []
    act = gl[["d", "pid", "min", "pts", "reb", "ast", "fg3m", "stl", "blk", "tov"]]
    m = pj.merge(act, on=["d", "pid"])
    for p in PIDX:
        pr = num(m["p_" + p])
        if p == "points" and pr.median() > 100:
            raise SystemExit("projection scale not understood")
        av = sum(m[c] for c in PSTAT[p])
        pm.append(pd.DataFrame({"d": m.d, "pid": m.pid, "prop": p, "bias": ((av - pr) / np.sqrt(pr.clip(lower=0) + 1)).values}))
    PE = pd.concat(pm, ignore_index=True).dropna()
    PE["sq"] = PE.bias ** 2
    ME = pd.DataFrame({"d": m.d, "pid": m.pid, "bias": (m["min"] - num(m.exp_min)).values}).dropna()
    ME["sq"] = ME.bias ** 2
    return att, GL, PE, ME


def history(L):
    """one row per (d, player, prop, side): residual, hit and line error. picks = daily top10 of p_win / value of each app."""
    X = L[L.st.isin(["W", "L"]) & L.pw.notna() & (L.pid > 0)].copy()
    X["w"] = (X.st == "W").astype(float)
    X["res"] = X.w - X.pw.astype(float)
    X["hit"] = X.w - .5
    z = (X.act - X.line) / X.sd10.clip(lower=.8)
    X["lz"] = np.where(X.side == "O", z, -z).clip(-3, 3)
    pay = np.where(X.app == "underdog", X.m / BE["underdog"], np.where(X.app.isin(["prizepicks", "betr"]), 1 / .5503, X.m))
    X["val"] = X.pw * pay
    picks = []
    ok = X[X.ok]
    for key in ("pw", "val"):
        o = ok.sort_values(["app", "d", key, "nk", "prop"], ascending=[True, True, False, True, True], kind="stable").drop_duplicates(["app", "d", "nk"])
        picks.append(o.groupby(["app", "d"], sort=False).head(10))
    keys = ["d", "pid", "prop", "side"]
    H = X.groupby(keys, sort=False).agg(res=("res", "mean"), hit=("hit", "mean"), lz=("lz", "mean"), team=("team", "first"), opp=("opp", "first")).reset_index()
    P = pd.concat(picks).groupby(keys, sort=False).agg(res=("res", "mean"), hit=("hit", "mean"), team=("team", "first"), opp=("opp", "first")).reset_index()
    for T in (H, P):
        T["fam"] = T["prop"].map(FAM).fillna("oth")
        T["team"], T["opp"] = T.team.fillna("?").astype(str), T.opp.fillna("?").astype(str)
        # centre on the expanding (strictly earlier days) mean of the same side x family, so a player score is his deviation
        for col in [c for c in ("res", "hit", "lz") if c in T]:
            T[col] = T[col].fillna(0)
            a = T.groupby(["side", "fam", "d"])[col].agg(["sum", "count"]).sort_index()
            cs = a.groupby(level=[0, 1]).cumsum() - a
            mu = (cs["sum"] / cs["count"].replace(0, np.nan)).fillna(0).rename("mu")
            T[col] = T[col] - T.join(mu, on=["side", "fam", "d"]).mu.values
    log("history rows", len(H), "pick rows", len(P))
    return H, P


DAY0 = np.datetime64("2023-10-01")


def dayn(d):
    return (np.asarray(d, "datetime64[D]") - DAY0).astype(np.int64)


class Hist:
    """expanding / windowed sums strictly before a day for an arbitrary key."""

    def __init__(s, H, keys, val):
        codes = H.groupby(keys, sort=False).ngroup().values
        s.keys = keys
        s.map = H[keys].assign(_c=codes).drop_duplicates(keys)
        k = codes.astype(np.int64) * 100000 + dayn(H.d.values)
        o = np.argsort(k, kind="stable")
        s.k = k[o]
        s.cs = np.concatenate([[0.], np.cumsum(H[val].values.astype(float)[o])])

    def look(s, C, win):
        c = C[s.keys].merge(s.map, on=s.keys, how="left")._c.fillna(-5).values.astype(np.int64)
        dn = G_dn(C)
        hi = np.searchsorted(s.k, c * 100000 + dn, side="left")
        if win == "all":
            lo = np.searchsorted(s.k, c * 100000, side="left")
        elif win == "prev":
            lo = np.searchsorted(s.k, c * 100000, side="left")
            y = C.d.str[:4].astype(int).values - (C.d.str[5:7].astype(int).values < 8)
            start = dayn(np.array([f"{v}-08-01" for v in y], "datetime64[D]"))
            hi = np.searchsorted(s.k, c * 100000 + start, side="left")
        else:
            lo = np.searchsorted(s.k, c * 100000 + np.maximum(dn - int(win), 0), side="left")
        return s.cs[hi] - s.cs[lo], (hi - lo).astype(float)


def G_dn(C):
    return C["_dn"].values


LEVELS = {"P": ["pid"], "PS": ["pid", "side"], "PPr": ["pid", "prop"], "PPS": ["pid", "prop", "side"], "PFS": ["pid", "fam", "side"],
          "T": ["team"], "TS": ["team", "side"], "OS": ["opp", "side"], "TFS": ["team", "fam", "side"]}
CELL1 = [k for k in ("mintier", "minvol", "usg", "starter", "age", "exper", "pos", "three", "foul", "role", "mintrend", "traded", "return", "restrict", "b2b",
                     "in4", "restadv", "alt", "travel", "tz", "home", "spread", "total", "blow", "pace", "dvpp", "dvpr", "dvpa", "slate", "wday",
                     "month", "phase", "tank", "elite", "tip")]
CELL2 = [("mintier", "spread"), ("starter", "blow"), ("starter", "spread"), ("mintier", "b2b"), ("age", "b2b"), ("age", "travel"), ("minvol", "spread"),
         ("return", "mintier"), ("phase", "mintier"), ("phase", "tank"), ("home", "mintier"), ("pos", "dvpp"), ("pos", "dvpr"), ("pos", "dvpa"),
         ("usg", "return"), ("role", "mintier"), ("traded", "mintier"), ("three", "home"), ("foul", "spread"), ("pos", "pace")]


def all_scores(C, W):
    """C: candidates (d,pid,prop,side,team,opp,line). -> {name: (kind, array)}; kind 'eff' (higher = better by construction) or 'feat'."""
    H, P, HH, att, GL, PE, ME = W
    C = C.reset_index(drop=True)
    C["fam"] = C["prop"].map(FAM).fillna("oth")
    C["_dn"] = dayn(C.d.values)
    S = {}
    for src, T, mets in (("all", H, ("res", "hit", "lz")), ("pick", P, ("res", "hit"))):
        for lv, keys in LEVELS.items():
            for met in mets:
                hh = HH[(src, lv, met)]
                for win in ("all", "60", "180", "prev"):
                    if src == "pick" and win == "60":
                        continue
                    s, n = hh.look(C, win)
                    for k in (10, 60):
                        v = np.where(n > 0, s / (n + k), np.nan)
                        S[f"{src}:{lv}:{met}:{win}:k{k}"] = ("eff", v.astype(np.float32))
    # projection error (standardised) and minutes error, signed for the side
    sign = np.where(C.side.values == "O", 1.0, -1.0)
    for name, T, keys in (("proj", PE, ["pid", "prop"]), ("projP", PE, ["pid"]), ("minerr", ME, ["pid"])):
        hb, hs = Hist(T, keys, "bias"), Hist(T, keys, "sq")
        for win in ("all", "60", "180"):
            s, n = hb.look(C, win)
            s2, _ = hs.look(C, win)
            for k in (5, 25):
                S[f"{name}:bias:{win}:k{k}"] = ("feat", np.where(n >= 3, sign * s / (n + k), np.nan).astype(np.float32))
            S[f"{name}:spread:{win}"] = ("feat", np.where(n >= 8, np.sqrt(s2 / np.maximum(n, 1)), np.nan).astype(np.float32))
    # predictability of the player-stat from game logs
    n = len(C)
    keys = ["cv10", "cv20", "cv40", "near1_20", "near2_20", "skew20", "skew40", "hr_line10", "hr_line20", "hr_line40", "med_gap20", "mean_med20",
            "sd_line20", "far_win20", "far_loss20", "mincv10", "n_games"]
    F = {k: np.full(n, np.nan, np.float32) for k in keys}
    cache = {}
    over = C.side.values == "O"
    for i, (pid, d, prop, line) in enumerate(zip(C.pid.values, C.d.values, C["prop"].values, C.line.values)):
        g = GL.get(pid)
        cols = PSTAT.get(prop)
        if g is None or cols is None:
            continue
        v = cache.get((pid, prop))
        if v is None:
            v = cache[(pid, prop)] = sum(g[1][c] for c in cols)
        j = g[0].searchsorted(d)
        if j < 5:
            continue
        F["n_games"][i] = j
        x40 = v[max(0, j - 40):j]
        x20, x10 = x40[-20:], x40[-10:]
        sg = 1.0 if over[i] else -1.0
        for lab, x in (("cv10", x10), ("cv20", x20), ("cv40", x40)):
            F[lab][i] = x.std() / max(x.mean(), .5)
        F["near1_20"][i] = (np.abs(x20 - line) <= 1).mean()
        F["near2_20"][i] = (np.abs(x20 - line) <= 2.5).mean()
        for lab, x in (("skew20", x20), ("skew40", x40)):
            s = x.std()
            F[lab][i] = ((x - x.mean()) ** 3).mean() / s ** 3 if s > 0 else 0
        for lab, x in (("hr_line10", x10), ("hr_line20", x20), ("hr_line40", x40)):
            F[lab][i] = (x > line).mean() if over[i] else (x < line).mean()
        med, sd = np.median(x20), max(x20.std(), .8)
        F["med_gap20"][i] = sg * (med - line) / sd
        F["mean_med20"][i] = (x20.mean() - med) / sd
        F["sd_line20"][i] = x20.std() / max(line, .5)
        F["far_win20"][i] = (sg * (x20 - line) > .5 * sd).mean()
        F["far_loss20"][i] = (sg * (x20 - line) < -.5 * sd).mean()
        m10 = g[1]["min"][max(0, j - 10):j]
        F["mincv10"][i] = np.nanstd(m10) / max(np.nanmean(m10), 5)
    for k, v in F.items():
        S["pred:" + k] = ("feat", v)
    # archetype / context cells: expanding shrunk residual of (bins, side, family) and (bins, side)
    Ca = C.merge(att, on=["d", "pid"], how="left")
    assert len(Ca) == len(C)
    for k in CELL1:
        Ca[k] = Ca[k].fillna(-1).astype(np.int16)
    S["pred:rotsd"] = ("feat", Ca.rot.values.astype(np.float32))
    Ha = HH["Ha"]
    for spec in [(a,) for a in CELL1] + CELL2:
        for extra in (["side"], ["side", "fam"]):
            keys = list(spec) + extra
            hh = HH.get(("cell", tuple(keys)))
            if hh is None:
                hh = HH[("cell", tuple(keys))] = Hist(Ha, keys, "res")
            s, nn = hh.look(Ca, "all")
            miss = (Ca[list(spec)] < 0).any(axis=1).values
            for k in (100,):
                v = np.where((nn >= 30) & ~miss, s / (nn + k), np.nan)
                S[f"cell:{'x'.join(spec)}:{'fam' if 'fam' in extra else 'side'}:k{k}"] = ("eff", v.astype(np.float32))
    return S


# ------------------------------------------------------------------ evaluation on matrices
LONG_PER = [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("test", "2026-10-01", END)]
SHORT_PER = [("dev", "2026-10-01", "2026-11-15"), ("val", "2026-11-16", "2026-12-01"), ("test", "2026-12-02", END)]


class Mat:
    """candidate legs of one ranking as a (days x slots) matrix."""

    def __init__(s, C):
        s.days, s.row = np.unique(C.d.values.astype("U10"), return_inverse=True)
        o = np.lexsort((-C.base.values, s.row))
        s.order = o
        row = s.row[o]
        start = np.searchsorted(row, np.arange(len(s.days)))
        col = np.arange(len(o)) - start[row]
        s.r, s.c = row, col
        s.W = int(col.max()) + 1
        fam = pd.factorize(pd.Series(C["prop"].values).map(FAM).fillna("oth") + C.side.values)[0]
        s.grp = row * 64 + fam[o]                                # null: scores move only within day x side x prop family
        s.valid = np.zeros((len(s.days), s.W), bool); s.valid[s.r, s.c] = True
        s.pr = s.put(C.pr.values, 0.); s.g = s.put(C.g.values, 0.); s.base = s.put(C.base.values, np.nan)

    def put(s, v, fill=np.nan):
        M = np.full((len(s.days), s.W), fill, np.float32)
        M[s.r, s.c] = np.asarray(v, np.float32)[s.order]
        return M

    def day_sums(s, key, Ns):
        """key: matrix (-inf = not allowed). -> {N: (per-day profit, graded count) of the top N}."""
        K = min(max(Ns), s.W)
        ix = np.argpartition(-key, K - 1, axis=1)[:, :K] if K < s.W else np.broadcast_to(np.arange(s.W), key.shape)
        sub = np.take_along_axis(key, ix, 1)
        o = np.argsort(-sub, axis=1, kind="stable")
        ix = np.take_along_axis(ix, o, 1)
        ok = np.take_along_axis(sub, o, 1) > -1e17
        P = np.cumsum(np.take_along_axis(s.pr, ix, 1) * ok, 1)
        g = np.cumsum(np.take_along_axis(s.g, ix, 1) * ok, 1)
        return {N: (P[:, min(N, K) - 1], g[:, min(N, K) - 1]) for N in Ns}


def masks(days, per):
    return [((days >= a) & (days <= b)) for _, a, b in per]


def rois(P, N, ms):
    return [P[m].sum() / max(N[m].sum(), 1) for m in ms], [N[m].sum() for m in ms]


def keys_for(M, name, kind, X, devm):
    """yield (variant, key-builder) for one score matrix X (NaN = unknown). Returns list of (op, key)."""
    v = X[devm][M.valid[devm]]
    v = v[np.isfinite(v)]
    if len(v) < 200:
        return []
    q20, q50, q80 = np.quantile(v, [.2, .5, .8])
    sd = float(v.std())
    if sd <= 0:
        return []
    z = np.where(np.isfinite(X), (X - float(v.mean())) / sd, 0.).astype(np.float32)
    z = np.clip(z, -4, 4)
    base = np.where(M.valid, np.nan_to_num(M.base, nan=-1e18), -1e18).astype(np.float64)
    bv = base[devm][M.valid[devm]]
    bsd = float(bv[bv > -1e17].std()) or 1.0
    ban = lambda keep: np.where(M.valid & keep, base, -1e18)
    nanx = ~np.isfinite(X)
    out = [("rr+.25", np.where(M.valid, base / bsd + .25 * z, -1e18)), ("rr+1", np.where(M.valid, base / bsd + z, -1e18)),
           ("tie", np.where(M.valid, np.floor(base / bsd * 5) * 100 + z, -1e18)),
           ("f20", ban(nanx | (X > q20))), ("f50", ban(nanx | (X > q50)))]
    if q80 > q20:
        out.append(("top20only", ban(X >= q80)))
    out.append(("alone", np.where(M.valid & ~nanx, z + base / bsd * 1e-3, -1e18)))
    if kind == "feat":
        out += [("rr-.25", np.where(M.valid, base / bsd - .25 * z, -1e18)), ("rr-1", np.where(M.valid, base / bsd - z, -1e18)),
                ("d80", ban(nanx | (X < q80))), ("d50", ban(nanx | (X < q50))), ("low20only", ban(X <= q20)),
                ("alone-", np.where(M.valid & ~nanx, -z + base / bsd * 1e-3, -1e18))]
    if (base[M.valid] <= -1e17).any():
        out = [(o, np.where(base > -1e17, k, -1e18)) for o, k in out]
    return out


def evaluate(job, C, S, per, Ns, perms):
    """C: candidates with base, pr, g. S: scores aligned to C. -> summary dict rows."""
    M = Mat(C)
    ms = masks(M.days, per)
    nd = len(M.days)
    bkey = np.where(M.valid, np.nan_to_num(M.base, nan=-1e18), -1e18)
    base = M.day_sums(bkey, Ns)
    broi = {N: rois(*base[N], ms) for N in Ns}
    names, res, Pd, Nd = [], [], [], []
    rng = np.random.default_rng(5)
    null_pass = np.zeros(perms); null_pass3 = np.zeros(perms)
    null_best_dev = np.full(perms, -9.); null_best_dev_val = np.full(perms, -9.); null_best_dev_test = np.full(perms, -9.)
    null_min = np.full(perms, -9.)
    # permutation: scores move among the candidates of the same day x side x family
    n = len(C)
    o1 = np.argsort(M.grp, kind="stable")
    ranks = [np.lexsort((rng.random(n), M.grp)) for _ in range(perms)]

    def permute(X, p):
        v = X[M.r, M.c]
        w = v.copy()
        w[o1] = v[ranks[p]]
        Y = np.full_like(X, np.nan)
        Y[M.r, M.c] = w
        return Y

    XS = {name: M.put(x) for name, (kind, x) in S.items()}
    for name, (kind, x) in S.items():
        for op, key in keys_for(M, name, kind, XS[name], ms[0]):
            for N, (P, Nn) in M.day_sums(key, Ns).items():
                r, n = rois(P, Nn, ms)
                names.append((name, op, N))
                up = [r[i] - broi[N][0][i] for i in range(3)]
                res.append(up + r + n)
                Pd.append(P.astype(np.float32)); Nd.append(Nn.astype(np.float32))
    R = np.array(res, float)
    V = len(R)
    if not V:
        return [], None
    need = np.array([[.25 * broi[nm[2]][1][i] for i in range(3)] for nm in names])
    enough = (R[:, 6:9] >= np.maximum(need, 30)).all(1)
    passed = enough & (R[:, 0] > 0) & (R[:, 1] > 0)
    # null: same variants on permuted scores
    for p in range(perms):
        best = []
        for name, (kind, x) in S.items():
            X = permute(XS[name], p)
            for op, key in keys_for(M, name, kind, X, ms[0]):
                for N, (P, Nn) in M.day_sums(key, Ns).items():
                    r, n = rois(P, Nn, ms)
                    best.append([r[i] - broi[N][0][i] for i in range(3)] + [float(all(n[i] >= max(.25 * broi[N][1][i], 30) for i in range(3)))])
        B = np.array(best)
        e = B[:, 3] > 0
        pa = e & (B[:, 0] > 0) & (B[:, 1] > 0)
        null_pass[p] = pa.sum(); null_pass3[p] = (pa & (B[:, 2] > 0)).sum()
        if e.any():
            i = np.where(e)[0][np.argmax(B[e, 0])]
            null_best_dev[p], null_best_dev_val[p], null_best_dev_test[p] = B[i, 0], B[i, 1], B[i, 2]
            null_min[p] = np.minimum(B[e, 0], B[e, 1]).max()
        if p % 10 == 9:
            log(job, "perm", p + 1)
    rows = []

    def ci(i, m):
        """day-clustered bootstrap of the ROI uplift over base, and of the ROI."""
        N = names[i][2]
        P, Nn, BP, BN = Pd[i][m], Nd[i][m], base[N][0][m], base[N][1][m]
        if len(P) < 5:
            return None
        r = np.random.default_rng(7)
        ix = r.integers(0, len(P), (2000, len(P)))
        a = P[ix].sum(1) / np.maximum(Nn[ix].sum(1), 1)
        d = a - BP[ix].sum(1) / np.maximum(BN[ix].sum(1), 1)
        return dict(roi=float(P.sum() / max(Nn.sum(), 1)), lo=float(np.quantile(a, .025)), hi=float(np.quantile(a, .975)),
                    up=float(P.sum() / max(Nn.sum(), 1) - BP.sum() / max(BN.sum(), 1)), ulo=float(np.quantile(d, .025)), uhi=float(np.quantile(d, .975)),
                    legs=int(Nn.sum()))

    def detail(tag, i):
        nm = names[i]
        rows.append(("cell", job, dict(tag=tag, score=nm[0], op=nm[1], N=nm[2], dev=ci(i, ms[0]), val=ci(i, ms[1]), test=ci(i, ms[2]),
                     pooled=ci(i, ms[0] | ms[1] | ms[2]), base_roi=broi[nm[2]][0], base_legs=broi[nm[2]][1])))

    picks = {}
    if enough.any():
        e = np.where(enough)[0]
        picks["devbest"] = e[np.argmax(R[e, 0])]
        mm = np.minimum(R[e, 0], R[e, 1])
        picks["devval_min"] = e[np.argmax(mm)]
        for N in Ns:
            f = [i for i in e if names[i][2] == N]
            if f:
                picks[f"devbest_N{N}"] = f[int(np.argmax(R[f, 0]))]
        # dev-chosen per score group (confirmed on val)
        grp = np.array([n_[0].split(":")[0] for n_ in names])
        for g_ in np.unique(grp):
            f = e[(grp[e] == g_) & (R[e, 1] > 0)]
            if len(f):
                picks["grp_" + g_] = f[np.argmax(R[f, 0])]
    for tag, i in picks.items():
        detail(tag, int(i))
    # family means: what passing variants do out of sample
    fam = {}
    for i, nm in enumerate(names):
        g_ = nm[0].split(":")[0] + ":" + (nm[0].split(":")[1] if nm[0].split(":")[0] in ("all", "pick") else "")
        for key in (g_, "op:" + nm[1], "ALL"):
            f = fam.setdefault(key, [0, 0, 0, 0.])
            f[0] += 1
            if passed[i]:
                f[1] += 1; f[2] += int(R[i, 2] > 0); f[3] += R[i, 2]
    mindv = float(np.minimum(R[enough, 0], R[enough, 1]).max()) if enough.any() else None
    db = picks.get("devbest")
    nz = perms > 0
    rows.append(("job", job, dict(variants=V, scores=len(S), days=nd, periods=[int(m.sum()) for m in ms], base_roi={N: broi[N][0] for N in Ns},
                 base_legs={N: broi[N][1] for N in Ns}, passed=int(passed.sum()), passed3=int((passed & (R[:, 2] > 0)).sum()),
                 passed_mean_test_up=float(R[passed, 2].mean()) if passed.any() else None,
                 null_passed=float(null_pass.mean()) if nz else None, null_passed_p95=float(np.quantile(null_pass, .95)) if nz else None,
                 null_passed3=float(null_pass3.mean()) if nz else None, null_passed3_p95=float(np.quantile(null_pass3, .95)) if nz else None,
                 devbest=None if db is None else [float(R[db, 0]), float(R[db, 1]), float(R[db, 2])],
                 null_devbest=[float(np.median(a)) for a in (null_best_dev, null_best_dev_val, null_best_dev_test)] if nz else None,
                 p_devbest_dev=None if (db is None or not nz) else float((null_best_dev >= R[db, 0]).mean()),
                 p_devbest_test=None if (db is None or not nz) else float((null_best_dev_test >= R[db, 2]).mean()),
                 best_min_devval=mindv, null_min_median=float(np.median(null_min)) if nz else None, null_min_p95=float(np.quantile(null_min, .95)) if nz else None,
                 p_min=None if (mindv is None or not nz) else float((null_min >= mindv).mean()), fam=fam)))
    chosen = {}
    for tag in ("devbest", "devval_min", "grp_all", "grp_pick", "grp_cell", "grp_pred", "grp_proj", "grp_projP", "grp_minerr"):
        if tag in picks:
            chosen[tag] = names[picks[tag]]
    return rows, chosen


# ------------------------------------------------------------------ long pools (all eligible legs, both sides)
def long_job(job):
    app, side, ranker = job
    name = f"{app[:2]}{side}:{ranker}"
    L = G["L"]
    X = L[(L.app == app) & (L.side == side) & L.ok & (L.pid > 0)]
    if app == "prizepicks":
        X = X[(X.line % 1) > .25]                                  # live rule: half-point lines
    be = BE[app]
    pay = np.asarray(X.m.values / be if app == "underdog" else (1 / be if be else X.m.values), float) * np.ones(len(X))
    base = {"pw": X.pw.values, "val": X.pw.values * pay - 1, "mkt": X.p_mkt.values}[ranker].astype(float)
    X = X.assign(base=base, pay=pay)
    X = X[np.isfinite(X.base)]
    X = X.sort_values(["d", "base", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    X = X.groupby("d", sort=False).head(80).reset_index(drop=True)
    if not len(X):
        return []
    X["pr"] = np.where(X.st == "W", X.pay - 1, np.where(X.st == "L", -1.0, 0.0))
    X["g"] = X.st.isin(["W", "L"]).astype(float)
    short = app in ("sleeper", "fliff")
    per = SHORT_PER if short else LONG_PER
    if app == "betr":
        per = [("dev", "2025-10-01", "2026-01-31")] + LONG_PER[1:]
    S = all_scores(X[["d", "pid", "prop", "side", "team", "opp", "line"]], G["W"])
    log(name, "cands", len(X), "scores", len(S))
    rows, _ = evaluate(name, X, S, per, [5, 10, 20], NNULL)
    log(name, "done")
    return rows


# ------------------------------------------------------------------ elected sets (exact slate7 / slate8 pools)
ELECTED = {  # key: (pool, N, structures, pair, app, short?)
    "UV": ("UV", 10, [("standard", 2)] + [("flex", k) for k in range(3, 7)], "underdog", False),
    "F2": ("FL_pub", 10, [("max", k) for k in range(2, 7)], "fliff", True),
    "F3": ("FF", 30, [("max", k) for k in range(2, 7)], "fliff", True),
    "S1": ("SL_strict", 10, [("max", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)], "sleeper", True),
    "ANH": ("ANH", 10, [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)], "prizepicks", True),
    "PPH": ("PPH", 10, [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)], "prizepicks", False),
    "BE": ("BE", 10, [("perfect", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)], "betr", False),
}


def elected_cands(key):
    pool = G["pools"][ELECTED[key][0]]
    nkmap, tm = G["nkmap"], G["tm"]
    rec, legs = [], []
    depth = 80 if key == "F3" else 60
    for d in sorted(pool):
        if d > END or d not in G["slate"]:
            continue
        for i, l in enumerate(pool[d][:depth]):
            pid = nkmap.get(l.nk, -1)
            t = tm.get((d, pid), ("", ""))
            be = BE[l.app]
            pay = l.m / be if l.app == "underdog" else (1 / be if be else l.m)
            rec.append((d, pid, l.prop, l.side, t[0], t[1], l.line, -i / 10.0, pay - 1 if l.st == "W" else (-1.0 if l.st == "L" else 0.0), 1.0 if l.st in "WL" else 0.0))
            legs.append(l)
    C = pd.DataFrame(rec, columns=["d", "pid", "prop", "side", "team", "opp", "line", "base", "pr", "g"])
    return C, legs


def apply(C, legs, x, kind, op, dev):
    """overlay on an elected pool -> {day: [Leg] best first}."""
    v = x[dev]; v = v[np.isfinite(v)]
    q20, q50, q80 = np.quantile(v, [.2, .5, .8])
    z = np.clip(np.where(np.isfinite(x), (x - v.mean()) / (v.std() or 1), 0.), -4, 4)
    b = C.base.values
    bsd = b[dev].std() or 1
    keep = np.ones(len(C), bool)
    nan = ~np.isfinite(x)
    key = b.copy()
    if op.startswith("rr"):
        key = b / bsd + float(op[2:]) * z
    elif op == "tie":
        key = np.floor(b / bsd * 5) * 100 + z
    elif op in ("alone", "alone-"):
        key = (z if op == "alone" else -z) + b / bsd * 1e-3
        keep = ~nan
    else:
        keep = {"f20": nan | (x > q20), "f50": nan | (x > q50), "d80": nan | (x < q80), "d50": nan | (x < q50), "top20only": x >= q80, "low20only": x <= q20}[op]
    out = {}
    for i in np.lexsort((-key, C.d.values)):
        if keep[i]:
            out.setdefault(C.d.values[i], []).append(legs[i])
    return out


def slips(key, tag, pool, label):
    pname, N, structs, app, short = ELECTED[key]
    days = sorted(d for d in G["slate"] if d <= END and d in pool)
    if not days:
        return []
    rows = []
    per = SHORT_PER if short else LONG_PER
    da = np.array(days)
    one = np.array([G["slate"].get(d, 0) <= 1 for d in days])
    for structure, k in structs:
        pair = "rank" if (key in ("F3",) or (key == "UV" and k == 4)) else "random"
        sd = S7.SetDef("x", N, k, structure, app, pair=pair)
        nm, Z, _, _ = S7.run([("x", sd)], {"x": pool}, G["slate"], 20, days, keep_slips=False)
        for era in (("today", "paid") if app == "underdog" else ("today",)):
            S_, N_, C, W = (Z[era][v].sum(0) for v in "SNCW")
            if not (S_ > 0).any():
                continue
            for p, a, b in per + [("26-27", "2026-07-01", END), ("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"),
                                  ("toNov8", "2026-07-01", "2026-11-08"), ("fromNov9", "2026-11-09", END), ("pooled", "2024-07-01", END)]:
                m = (da >= a) & (da <= b)
                if not m.any() or not (S_[:, m] > 0).any():
                    continue
                r = S7.summarize(da[m], one[m], S_[:, m], N_[:, m], C[:, m], W[:, m])
                if r:
                    rows.append(("slip", key, dict(tag=tag, label=label, structure=structure, k=k, era=era, period=p, **r)))
    return rows


def elected_job(key):
    pname, N, structs, app, short = ELECTED[key]
    C, legs = elected_cands(key)
    if not len(C):
        return []
    S = all_scores(C, G["W"])
    per = SHORT_PER if short else LONG_PER
    if key == "BE":
        per = [("dev", "2025-10-01", "2026-01-31")] + LONG_PER[1:]
    log(key, "cands", len(C), "days", C.d.nunique())
    rows, chosen = evaluate("el:" + key, C, S, per, sorted({5, min(N, 10)}), NNULL)
    dev = ((C.d >= per[0][1]) & (C.d <= per[0][2])).values
    rows += slips(key, "base", apply(C, legs, C.base.values.astype(float), "feat", "rr+0", dev), "base")
    done = set()
    for tag, (score, op, n_) in (chosen or {}).items():
        if (score, op) in done:
            continue
        done.add((score, op))
        kind, x = S[score]
        rows += slips(key, tag, apply(C, legs, x.astype(float), kind, op, dev), f"{score}|{op}|chosenN{n_}")
    # named filters: low-variance player-stats (power) and high-skew (Under), bad player history out
    for tag, score, op in (("lowcv", "pred:cv20", "d50"), ("highskew", "pred:skew20", "f50"), ("lownear", "pred:near1_20", "d50"),
                           ("playergood", "all:PS:res:all:k10", "f20"), ("pickgood", "pick:P:res:all:k10", "f20")):
        kind, x = S[score]
        if np.isfinite(x[dev]).sum() > 100:
            rows += slips(key, tag, apply(C, legs, x.astype(float), kind, op, dev), f"{score}|{op}")
    log(key, "done", len(rows))
    return rows


def safe(job):
    try:
        return elected_job(job) if isinstance(job, str) else long_job(job)
    except Exception:
        import traceback
        tb = traceback.format_exc()[-1500:]
        log("ERROR", job, tb)
        return [("error", str(job), dict(tb=tb))]


def save(c, rows, first=False):
    with c.cursor() as cur:
        if first:
            cur.execute(f"DROP TABLE IF EXISTS {NS}x2_player9_out")
            cur.execute(f"CREATE TABLE {NS}x2_player9_out (id serial, section text, job text, data jsonb)")
        with cur.copy(f"COPY {NS}x2_player9_out (section, job, data) FROM STDIN") as cp:
            for sec, job, d in rows:
                cp.write_row((sec, job, json.dumps(S7.clean(d))))


def prepare_world(L, sp, sg, gl, pj):
    att, GL, PE, ME = prep(L, sp, sg, gl, pj)
    H, P = history(L)
    HH = {}
    for src, T, mets in (("all", H, ("res", "hit", "lz")), ("pick", P, ("res", "hit"))):
        for lv, keys in LEVELS.items():
            for met in mets:
                HH[(src, lv, met)] = Hist(T, keys, met)
    Ha = H.merge(att, on=["d", "pid"], how="inner")
    HH["Ha"] = Ha
    nk = L[L.pid > 0].groupby("nk").pid.first().to_dict()
    tm = {(d, p): (t, o) for d, p, t, o in L[["d", "pid", "team", "opp"]].drop_duplicates(["d", "pid"]).itertuples(index=False)}
    G.update(L=L, W=(H, P, HH, att, GL, PE, ME), nkmap=nk, tm=tm)
    log("world ready", len(att), len(PE), len(ME), len(Ha))


def main():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='900s'")
    c.execute("SET max_parallel_workers_per_gather=0")
    # elected pools first (cheap), through the slate7 / slate8 loaders
    c.execute("SET enable_nestloop=off")   # hash joins for the pool loaders: same rows; nested loops take hours on the shared DB
    udv = L8.raw_udv(c)
    L8.GR.update(L8.raw_grades(c))
    pools, slate = L8.load("drop", c, udv)
    c.execute("SET statement_timeout='900s'")
    G.update(pools=pools, slate=dict(slate))
    log("elected pools", {k: len(pools.get(v[0], {})) for k, v in ELECTED.items()})
    L, sp, sg, gl, pj = load(c)
    for d, x in L[L.d > max(slate)].groupby("d"):
        G["slate"][d] = x.game.nunique()
    c.close()
    prepare_world(L, sp, sg, gl, pj)
    del L, sp, sg, gl, pj, udv
    jobs = [("underdog", s, r) for s in "UO" for r in ("val", "pw", "mkt")] + [("prizepicks", s, r) for s in "UO" for r in ("pw", "mkt")] + \
           [("betr", s, r) for s in "UO" for r in ("pw", "mkt")] + [(a, s, r) for a in ("sleeper", "fliff") for s in "UO" for r in ("val", "pw")]
    ctx = mp.get_context("fork")
    first = True

    def flush(rows):
        nonlocal first
        w = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        save(w, rows, first)
        w.close()
        first = False
    nw = int(os.environ.get("NW", str(min(4, os.cpu_count() or 2))))
    flush([("meta", "all", dict(nnull=NNULL, stage=STAGE))])
    with ctx.Pool(nw, maxtasksperchild=1) as pool:
        for rows in pool.imap_unordered(safe, list(ELECTED) + jobs, chunksize=1):
            flush(rows)
    log("DONE")


if __name__ == "__main__":
    main()
