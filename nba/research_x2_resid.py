#!/usr/bin/env python3
"""
X2 market-anchored residual model (research only). Reads nba_research.x2_legs, x2_signals_player,
x2_signals_game, nba_score.board_scored. Writes ONLY nba_research.x2_resid_out.

One row per (date, player, prop, line), oriented to Over. Offset = logit(de-vigged market P(over))
where priced, else logit(0.5). Every model is fitted on dates strictly before the month it scores.
Env: STAGE=sample|all   POP=reg|alt   WRITE=1
"""
import io, os, sys, json, time, subprocess, warnings
import numpy as np, pandas as pd, psycopg
warnings.filterwarnings("ignore")

STAGE = os.environ.get("STAGE", "sample")
POP = os.environ.get("POP", "reg")
WRITE = os.environ.get("WRITE", "1") == "1"
HOLD = pd.Timestamp("2026-10-01")
APPS = ["prizepicks", "underdog", "sleeper", "betr", "betr_us_dfs", "fliff", "fliff_sb", "pick6"]
BOOKS = ["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]
LAM = 200.0
T0 = time.time()
RNG = np.random.default_rng(7)


def log(*a):
    print(f"[{time.time()-T0:7.1f}s]", *a, flush=True)


def copy_df(conn, sql):
    buf = io.BytesIO()
    with conn.cursor() as cur:
        with cur.copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as cp:
            for chunk in cp:
                buf.write(chunk)
    buf.seek(0)
    d = pd.read_csv(buf, low_memory=False)
    for c in d.columns:          # postgres booleans arrive as t / f
        if not pd.api.types.is_numeric_dtype(d[c]):
            vals = set(d[c].dropna().unique())
            if vals and vals <= {"t", "f"}:
                d[c] = d[c].map({"t": 1.0, "f": 0.0}).astype(np.float32)
    return d


def months(a, b):
    s = pd.Timestamp(a)
    while s <= pd.Timestamp(b):
        e = s + pd.offsets.MonthBegin(1)
        yield s.date(), min(e.date(), (pd.Timestamp(b) + pd.Timedelta(days=1)).date())
        s = e


RANGES = [("2026-10-20", "2026-11-30")] if STAGE == "sample" else [
    ("2024-10-22", "2025-06-30"), ("2025-10-21", "2026-06-30"), ("2026-10-20", "2026-12-22")]


def logit(p):
    p = np.clip(p, 0.005, 0.995)
    return np.log(p / (1 - p))


def expit(x):
    return 1 / (1 + np.exp(-x))


# ---------------------------------------------------------------- load
LEG_COLS = ("game_date,season,app,player_id,prop,line,side,line_type,mult,mult_model,void,won,p_mkt,n_books,"
            + ",".join(BOOKS) + ",hr5,hr10,hr20,hr_season,mean10,sd10,mean20,sd20,min5,min10,rest_days,gp,"
            "spread,total,b2b,opp_b2b,is_home")


def load_legs(conn):
    out = []
    apps = "','".join(APPS)
    for a0, b0 in RANGES:
        for a, b in months(a0, b0):
            # alt population also needs the regular lines of the day (main line reference)
            where = "line_type='regular'" if POP == "reg" else "line_type<>'promo'"
            d = copy_df(conn, f"SELECT {LEG_COLS} FROM nba_research.x2_legs WHERE app IN ('{apps}') "
                              f"AND game_date>='{a}' AND game_date<'{b}' AND {where} "
                              "AND player_id IS NOT NULL AND playable IS DISTINCT FROM false")
            if len(d):
                for c in d.columns:
                    if d[c].dtype == np.float64:
                        d[c] = d[c].astype(np.float32)
                out.append(d)
        log("legs loaded through", b0, sum(len(x) for x in out))
    d = pd.concat(out, ignore_index=True)
    d["game_date"] = pd.to_datetime(d.game_date)
    d["app"] = d.app.replace({"betr_us_dfs": "betr"})
    for c in ["void", "b2b", "opp_b2b", "is_home"]:
        d[c] = d[c].map({"t": 1.0, "f": 0.0, True: 1.0, False: 0.0}).astype(np.float32)
    d["prop"] = d.prop.astype(str)
    d["line"] = d.line.astype(float).round(2)
    # sportsbook rows are not pick'em lines; yes/no long shots have no 50% line meaning
    period = d["prop"].str.contains("q1|q4|h1|h2|1h", regex=True) & ~d["prop"].str.startswith("to_")
    d = d[(d.app != "fliff_sb") & (d["prop"].isin(FAMILY) | period)].reset_index(drop=True)
    return d


def unique_legs(d):
    """Over-oriented, one row per date/player/prop/line."""
    u = d.copy()
    under = (u.side == "U").values
    u.loc[under, "won"] = 1 - u.loc[under, "won"]
    for c in ["p_mkt"] + BOOKS + ["hr5", "hr10", "hr20", "hr_season"]:
        u.loc[under, c] = 1 - u.loc[under, c]
    u["_o"] = under.astype(np.int8)
    u = u.sort_values(["game_date", "player_id", "prop", "line", "_o"])
    key = ["game_date", "player_id", "prop", "line"]
    g = u.groupby(key, sort=False)
    out = g.first().reset_index()          # first non-null per column, Over rows first
    out["p_mkt"] = g.p_mkt.mean().values
    for a in APPS:
        if a == "betr_us_dfs":
            continue
        has = u.loc[u.app == a, key].drop_duplicates()
        has["has_" + a] = 1.0
        out = out.merge(has, on=key, how="left")
        out["has_" + a] = out["has_" + a].fillna(0).astype(np.float32)
    return out.drop(columns=["app", "side", "_o", "mult", "mult_model", "line_type", "void"])


SIG_PROP = {p: p for p in ["points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers",
                           "pra", "pts_reb", "pts_ast", "reb_ast", "stocks"]}
SIG_PROP["fantasy_points"] = "fantasy"
FAMILY = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes",
          "pra": "combo", "pts_reb": "combo", "pts_ast": "combo", "reb_ast": "combo",
          "steals": "defense", "blocks": "defense", "stocks": "defense", "turnovers": "turnovers",
          "fantasy_points": "fantasy"}
FAMS = ["points", "rebounds", "assists", "threes", "combo", "defense", "turnovers", "fantasy", "period"]

PSIG = ("min_l1 min_l3 min_l5 min_l10 min_std min_trend role_jump_min role_up role_down started_last starter_share_l10 "
        "games_since_return usg_l10 usg_trend days_rest g_last7 team_rest_days opp_rest_days travel_km tz_change "
        "travel_east high_alt_venue team_three_in_4 opp_def_rtg_l10 opp_pace_l10 team_pace_l10 opp_allow_pts_l10 "
        "opp_allow_reb_l10 opp_allow_ast_l10 opp_allow_fg3m_l10 opp_forced_tov_std inj_status_w tm_vac_min_w "
        "tm_vac_pts_w tm_vac_reb_w tm_vac_ast_w tm_vac_usg_w tm_vac_min_new_w tm_out_n_w opp_out_n_w opp_vac_min_w "
        "opp_out_def_quality_w").split()
GSIG = ("blowout_p15 implied_home implied_away crew_fta_vs_lg crew_pf_vs_lg crew_pts_vs_lg crew_pace_vs_lg "
        "crew_homew_vs_lg").split()


def load_signals(conn, u):
    cols = set(copy_df(conn, "SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' "
                             "AND table_name='x2_signals_player'").column_name)
    want = [c for c in PSIG if c in cols]
    for p in sorted(set(SIG_PROP.values())):
        for suf in ["_l10_med", "_venue_mean", "_vsopp_mean"]:
            if p + suf in cols:
                want.append(p + suf)
        if f"mkt_{p}_line" in cols:
            want.append(f"mkt_{p}_line")
        if f"dvp_{p}" in cols:
            want.append(f"dvp_{p}")
    log("signal cols", len(want), "missing", [c for c in PSIG if c not in cols])
    out = []
    for a0, b0 in RANGES:
        out.append(copy_df(conn, "SELECT game_date,player_id,game_id AS sig_game," + ",".join(f'"{c}"' for c in want)
                           + f" FROM nba_research.x2_signals_player WHERE game_date>='{a0}' AND game_date<='{b0}'"))
    s = pd.concat(out, ignore_index=True)
    s["game_date"] = pd.to_datetime(s.game_date)
    s["player_id"] = s.player_id.astype("int64")
    g = copy_df(conn, "SELECT game_date,game_id AS sig_game," + ",".join(GSIG) + " FROM nba_research.x2_signals_game")
    g["game_date"] = pd.to_datetime(g.game_date)
    s = s.merge(g, on=["game_date", "sig_game"], how="left")
    u["player_id"] = u.player_id.astype("int64")
    u = u.merge(s, on=["game_date", "player_id"], how="left")
    log("signals joined", u.sig_game.notna().mean())
    # pick the column of the leg's own prop
    for name, pat in [("s_med", "{p}_l10_med"), ("s_venue", "{p}_venue_mean"), ("s_vsopp", "{p}_vsopp_mean"),
                      ("s_mktline", "mkt_{p}_line"), ("s_dvp", "dvp_{p}")]:
        v = np.full(len(u), np.nan, np.float32)
        for prop, p in SIG_PROP.items():
            c = pat.format(p=p)
            if c in u.columns:
                m = (u["prop"] == prop).values
                v[m] = u.loc[m, c].astype(np.float32)
        u[name] = v
    drop = [c for c in u.columns if c.startswith("mkt_") or c.startswith("dvp_")
            or c.endswith(("_l10_med", "_venue_mean", "_vsopp_mean"))]
    return u.drop(columns=drop)


BS_PROP = {"fantasy_score": "fantasy_points", "fg3a": "threes_attempted"}


def load_old(conn, u):
    out = []
    for a0, b0 in RANGES:
        for a, b in months(a0, b0):
            d = copy_df(conn, "SELECT game_date,player_id,prop,line,avg(baseline_hp) AS baseline_hp,"
                              "avg(final_hp) AS final_hp FROM nba_score.board_scored "
                              f"WHERE game_date>='{a}' AND game_date<'{b}' AND side='Over' "
                              "AND player_id ~ '^[0-9]+$' GROUP BY 1,2,3,4")
            if len(d):
                d["game_date"] = pd.to_datetime(d.game_date)
                d["prop"] = d.prop.replace(BS_PROP)
                d["line"] = d.line.astype(float).round(2)
                out.append(d)
        log("board_scored through", b0)
    o = pd.concat(out, ignore_index=True).groupby(["game_date", "player_id", "prop", "line"], as_index=False).mean()
    u = u.merge(o, on=["game_date", "player_id", "prop", "line"], how="left")
    log("old hp joined share", u.final_hp.notna().mean())
    return u


# ---------------------------------------------------------------- features
def prior_resid(u, keys, k):
    """sum(won - base) / (n + k) over STRICTLY EARLIER dates for the key group."""
    t = u.loc[u.won.notna(), keys + ["game_date"]].copy()
    t["r"] = (u.loc[t.index, "won"] - u.loc[t.index, "base_p"]).astype(float)
    a = t.groupby(keys + ["game_date"]).r.agg(["sum", "count"]).reset_index().sort_values(keys + ["game_date"])
    g = a.groupby(keys)
    a["cs"] = g["sum"].cumsum() - a["sum"]
    a["cn"] = g["count"].cumsum() - a["count"]
    a["v"] = a.cs / (a.cn + k)
    m = u[keys + ["game_date"]].merge(a[keys + ["game_date", "v"]], on=keys + ["game_date"], how="left")
    return m.v.values.astype(np.float32)


def build_features(u, main_ref):
    u = u.reset_index(drop=True)
    u["base_p"] = u.p_mkt.fillna(0.5)
    u["family"] = u["prop"].map(FAMILY).fillna("period")
    L = u.line.values.astype(float)
    sdf = np.fmax(np.nan_to_num(u.sd20.fillna(u.sd10).values.astype(float)), 0.7 * np.sqrt(np.maximum(L, 0.5)))
    F = {}
    G = {}

    def add(group, name, val):
        v = np.array(val, dtype=np.float32, copy=True)
        v[~np.isfinite(v)] = np.nan
        F[name] = v
        G.setdefault(group, []).append(name)

    col = lambda c: u[c].values.astype(float) if c in u.columns else np.full(len(u), np.nan)
    z = lambda ref: np.clip((L - ref) / sdf, -5, 5)
    # a: line against the player's own recent level
    add("a_line_vs_form", "gap_mean10", z(col("mean10")))
    add("a_line_vs_form", "gap_mean20", z(col("mean20")))
    add("a_line_vs_form", "gap_med10", z(col("s_med")))
    add("a_line_vs_form", "gap_venue", z(col("s_venue")))
    add("a_line_vs_form", "cv20", sdf / np.sqrt(np.maximum(L, 0.5)))
    # b: minutes and role
    add("b_minutes_role", "min5_10", col("min5") - col("min10"))
    add("b_minutes_role", "min1_10", col("min_l1") - col("min_l10"))
    add("b_minutes_role", "min3_10", col("min_l3") - col("min_l10"))
    add("b_minutes_role", "min_trend", col("min_trend"))
    add("b_minutes_role", "role_jump", col("role_jump_min"))
    add("b_minutes_role", "role_up", col("role_up"))
    add("b_minutes_role", "role_down", col("role_down"))
    add("b_minutes_role", "start_change", col("started_last") - col("starter_share_l10"))
    add("b_minutes_role", "min_cv", col("min_std") / np.maximum(col("min_l10"), 5))
    add("b_minutes_role", "games_since_return", np.minimum(col("games_since_return"), 15))
    # c: book disagreement and line against the market's main line
    lb = np.column_stack([logit(u[b].values.astype(float)) for b in BOOKS])
    mk = logit(col("p_mkt"))
    n = np.isfinite(lb).sum(1)
    add("c_books", "book_sd", np.where(n >= 2, np.nanstd(lb, axis=1), np.nan))
    for i, b in enumerate(BOOKS):
        add("c_books", b[2:] + "_vs_cons", np.where(n >= 2, lb[:, i] - mk, np.nan))
    add("c_books", "n_books", col("n_books"))
    add("c_books", "one_book", (col("n_books") == 1).astype(float))
    add("c_books", "gap_mktline", z(col("s_mktline")))
    key = ["game_date", "player_id", "prop"]
    for nm, cond, val in [("gap_pinline", u.p_pin.notna(), (u.p_pin - 0.5).abs()),
                          ("gap_mainline2", u.n_books >= 2, (u.p_mkt - 0.5).abs())]:
        t = u.loc[cond, key + ["line"]].copy()
        t["d"] = val[cond].values
        t = t.sort_values("d").drop_duplicates(key).rename(columns={"line": "ref"})
        ref = u[key].merge(t[key + ["ref"]], on=key, how="left").ref.values
        add("c_books", nm, z(ref.astype(float)))
    # d: cross-app lines
    xx = u[key].merge(main_ref, on=key, how="left")
    add("d_cross_app", "gap_xapp_med", z(xx.xmed.values))
    add("d_cross_app", "gap_pp_std", z(xx.pp.values))
    add("d_cross_app", "gap_ud_std", z(xx.ud.values))
    add("d_cross_app", "xapp_range", (xx.xmax.values - xx.xmin.values) / sdf)
    add("d_cross_app", "n_apps_exact", u[[c for c in u.columns if c.startswith("has_")]].sum(axis=1).values)
    # e: rest / schedule / travel
    for nm, v in [("rest", np.minimum(col("rest_days"), 7)), ("b2b", col("b2b")), ("opp_b2b", col("opp_b2b")),
                  ("home", col("is_home")), ("days_rest", np.minimum(col("days_rest"), 10)), ("g_last7", col("g_last7")),
                  ("team_rest", np.minimum(col("team_rest_days"), 7)), ("opp_rest", np.minimum(col("opp_rest_days"), 7)),
                  ("travel_km", col("travel_km") / 1000), ("tz", col("tz_change")), ("east", col("travel_east")),
                  ("altitude", col("high_alt_venue")), ("3in4", col("team_three_in_4"))]:
        add("e_rest_travel", nm, v)
    # f: spread / total / blowout
    asp = np.abs(col("spread"))
    mins = col("min10")
    imp = np.where(col("is_home") == 1, col("implied_home"), col("implied_away"))
    for nm, v in [("spread", col("spread")), ("abs_spread", asp), ("total", col("total") - 228), ("implied", imp - 114),
                  ("blowout", col("blowout_p15")), ("blow_x_starter", asp * (mins >= 28)),
                  ("blow_x_bench", asp * (mins < 20))]:
        add("f_spread_total", nm, v)
    # g: opponent and pace
    fam = u.family.values
    allow = np.select([fam == "rebounds", fam == "assists", fam == "threes"],
                      [col("opp_allow_reb_l10"), col("opp_allow_ast_l10"), col("opp_allow_fg3m_l10")],
                      col("opp_allow_pts_l10"))
    scale = np.select([fam == "rebounds", fam == "assists", fam == "threes"], [44.0, 26.0, 13.0], 114.0)
    for nm, v in [("opp_def", col("opp_def_rtg_l10") - 114), ("opp_pace", col("opp_pace_l10") - 100),
                  ("team_pace", col("team_pace_l10") - 100), ("opp_allow", allow / scale - 1), ("dvp", col("s_dvp") - 1),
                  ("vs_opp", np.clip((col("s_vsopp") - col("mean20")) / sdf, -4, 4)),
                  ("forced_tov_x", col("opp_forced_tov_std") * (fam == "turnovers"))]:
        add("g_opp_pace", nm, v)
    # h: teammates out / usage
    vac = np.select([fam == "rebounds", fam == "assists"], [col("tm_vac_reb_w") / 44, col("tm_vac_ast_w") / 26],
                    col("tm_vac_pts_w") / 114)
    inj = u.inj_status_w.astype(str).values if "inj_status_w" in u.columns else np.array([""] * len(u))
    for nm, v in [("vac_min", col("tm_vac_min_w") / 48), ("vac_usg", col("tm_vac_usg_w")), ("vac_stat", vac),
                  ("vac_new", col("tm_vac_min_new_w") / 48), ("out_n", col("tm_out_n_w")),
                  ("opp_out_n", col("opp_out_n_w")), ("opp_vac", col("opp_vac_min_w") / 48),
                  ("opp_out_defq", col("opp_out_def_quality_w")), ("usg", col("usg_l10")), ("usg_trend", col("usg_trend")),
                  ("vac_x_usg", col("tm_vac_usg_w") * col("usg_l10")),
                  ("vacnew_x_min", col("tm_vac_min_new_w") / 48 * col("min10") / 30),
                  ("self_q", (inj == "Questionable").astype(float)), ("self_prob", (inj == "Probable").astype(float))]:
        add("h_teammate_usage", nm, v)
    # i: referees (2024-26 crew comes from the box score)
    for c in ["crew_fta_vs_lg", "crew_pf_vs_lg", "crew_pts_vs_lg", "crew_pace_vs_lg", "crew_homew_vs_lg"]:
        add("i_referee", c, col(c))
    # j: context
    for f in FAMS:
        add("j_context", "fam_" + f, (fam == f).astype(float))
    add("j_context", "log_line", np.log(np.maximum(L, 0.5)))
    for a in ["prizepicks", "underdog", "sleeper", "betr", "fliff"]:
        add("j_context", "on_" + a, col("has_" + a))
    add("j_context", "min_star", (mins >= 32).astype(float))
    add("j_context", "min_start", ((mins >= 26) & (mins < 32)).astype(float))
    add("j_context", "min_bench", (mins < 18).astype(float))
    add("j_context", "log_gp", np.log1p(col("gp")))
    start = u.groupby("season").game_date.transform("min")
    dis = (u.game_date - start).dt.days.values.astype(float)
    add("j_context", "days_in", dis / 100)
    add("j_context", "opening", (dis < 21).astype(float))
    # k: old system numbers (built after the fact for back data: NOT provably as-of)
    add("k_old_hp", "old_baseline", logit(col("baseline_hp")) - logit(u.base_p.values.astype(float)))
    add("k_old_hp", "old_final", logit(col("final_hp")) - logit(u.base_p.values.astype(float)))
    # l: historical hit rate
    for c in ["hr5", "hr10", "hr20", "hr_season"]:
        add("l_hit_rate", c, col(c) - 0.5)
    u["_pl"] = u.player_id
    add("l_hit_rate", "player_prop_resid", prior_resid(u, ["_pl", "prop"], 20))
    add("l_hit_rate", "player_resid", prior_resid(u, ["_pl"], 60))
    add("l_hit_rate", "prop_resid", prior_resid(u, ["prop"], 500))
    X = pd.DataFrame(F, index=u.index)
    return u, X, G


def main_lines(d):
    r = d[d.line_type == "regular"]
    key = ["game_date", "player_id", "prop"]
    per = r.groupby(key + ["app"], as_index=False).line.median()
    m = per.groupby(key).line.agg(["median", "min", "max"]).reset_index().rename(
        columns={"median": "xmed", "min": "xmin", "max": "xmax"})
    for a, n in [("prizepicks", "pp"), ("underdog", "ud")]:
        t = per[per.app == a][key + ["line"]].rename(columns={"line": n})
        m = m.merge(t, on=key, how="left")
    m["player_id"] = m.player_id.astype("int64")
    return m


# ---------------------------------------------------------------- models
def irls(Z, y, off, lam, beta=None, iters=12):
    p = Z.shape[1]
    beta = np.zeros(p) if beta is None else beta.copy()
    pen = np.full(p, lam)
    pen[0] = 1e-6
    for _ in range(iters):
        mu = expit(off + Z @ beta)
        W = mu * (1 - mu)
        g = Z.T @ (y - mu) - pen * beta
        H = (Z * W[:, None]).T @ Z + np.diag(pen)
        step = np.linalg.solve(H, g)
        beta += step
        if np.abs(step).max() < 1e-5:
            break
    return beta


class WF:
    """monthly expanding walk-forward over graded rows"""

    def __init__(s, u, X):
        s.u, s.X = u, X
        s.graded = u.won.notna().values
        s.date = u.game_date.values
        s.month = u.game_date.values.astype("datetime64[M]")
        first = np.datetime64("2026-11") if STAGE == "sample" else np.datetime64("2024-12")
        s.folds = [m for m in np.unique(s.month) if m >= first]
        s.off = logit(u.base_p.values.astype(float))
        s.y = u.won.fillna(0).values.astype(float)

    def design(s, feats, tr, idx):
        cols = [np.ones(len(idx))]
        names = ["icpt"]
        for f in feats:
            v = s.X[f].values
            t = v[tr]
            ok = np.isfinite(t)
            if ok.sum() < 200:
                continue
            mu = float(t[ok].mean())
            sd = float(t[ok].std())
            if sd < 1e-6:
                continue
            c = (v[idx].astype(float) - mu) / sd
            c[~np.isfinite(c)] = 0.0
            cols.append(np.clip(c, -8, 8))
            names.append(f)
        return np.column_stack(cols), names

    def lr(s, feats, freeze=False):
        pred = np.full(len(s.u), np.nan)
        coefs = []
        warm = {}
        for m in s.folds:
            cut = m.astype("datetime64[D]")
            if freeze and cut > np.datetime64("2026-10-01"):
                cut = np.datetime64("2026-10-01")
            tr = np.where(s.graded & (s.date < cut))[0]
            te = np.where(s.month == m)[0]
            if len(tr) < 500 or not len(te):
                continue
            if len(tr) > 700000:
                tr = np.sort(RNG.choice(tr, 700000, replace=False))
            idx = np.concatenate([tr, te])
            Z, names = s.design(feats, tr, idx)
            b0 = warm.get(tuple(names))
            b = irls(Z[:len(tr)], s.y[tr], s.off[tr], LAM, b0)
            warm[tuple(names)] = b
            pred[te] = expit(s.off[te] + Z[len(tr):] @ b)
            coefs.append(dict(zip(names, b)))
        return pred, coefs

    def gbm(s, feats, lgb):
        pred = np.full(len(s.u), np.nan)
        M = s.X[feats].values.astype(np.float32)
        M = np.column_stack([M, s.off.astype(np.float32)])
        imp = None
        for m in s.folds:
            tr = np.where(s.graded & (s.date < m.astype("datetime64[D]")))[0]
            te = np.where(s.month == m)[0]
            if len(tr) < 3000 or not len(te):
                continue
            if len(tr) > 600000:
                tr = np.sort(RNG.choice(tr, 600000, replace=False))
            ds = lgb.Dataset(M[tr], s.y[tr], init_score=s.off[tr], free_raw_data=True)
            bst = lgb.train({"objective": "binary", "num_leaves": 15, "learning_rate": 0.02, "min_data_in_leaf": 2000,
                             "lambda_l2": 20.0, "feature_fraction": 0.7, "bagging_fraction": 0.8, "bagging_freq": 1,
                             "verbosity": -1, "seed": 7}, ds, num_boost_round=200)
            pred[te] = expit(s.off[te] + bst.predict(M[te], raw_score=True))
            imp = dict(zip(feats + ["offset"], bst.feature_importance("gain")))
        return pred, imp

    def recal(s, pred):
        """intercept+slope fitted on earlier out-of-sample predictions only"""
        out = pred.copy()
        lp = logit(pred)
        for m in s.folds:
            tr = np.where(s.graded & np.isfinite(pred) & (s.date < m.astype("datetime64[D]")))[0]
            te = np.where((s.month == m) & np.isfinite(pred))[0]
            if len(tr) < 2000 or not len(te):
                continue
            Z = np.column_stack([np.ones(len(tr)), lp[tr]])
            b = irls(Z, s.y[tr], np.zeros(len(tr)), 1.0, np.array([0.0, 1.0]))
            out[te] = expit(b[0] + b[1] * lp[te])
        return out


# ---------------------------------------------------------------- evaluation
def ll_vec(y, p):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def periods(u):
    d = u.game_date
    return {"pre(2024-12..2026-09)": (d < HOLD).values,
            "2024-25": (u.season == "2024-25").values, "2025-26": (u.season == "2025-26").values,
            "2026-27_holdout": (d >= HOLD).values, "26A": ((d >= HOLD) & (d < "2026-11-09")).values,
            "26B": (d >= "2026-11-09").values}


class Boot:
    def __init__(s, days, R):
        s.inv = pd.factorize(days)[0]
        s.nd = s.inv.max() + 1
        s.W = RNG.multinomial(s.nd, np.ones(s.nd) / s.nd, size=R).astype(float)

    def mean(s, x):
        sd = np.bincount(s.inv, x, s.nd)
        nd = np.bincount(s.inv, minlength=s.nd).astype(float)
        dist = (s.W @ sd) / (s.W @ nd)
        return float(sd.sum() / nd.sum()), dist


def auc(y, p, w=None, pre=None):
    if pre is None:
        uq, inv = np.unique(p, return_inverse=True)
        pre = (inv, len(uq))
    inv, k = pre
    w = np.ones(len(y)) if w is None else w
    pos = np.bincount(inv, w * y, k)
    neg = np.bincount(inv, w * (1 - y), k)
    cn = np.cumsum(neg) - neg / 2
    return float((pos * cn).sum() / max(pos.sum() * neg.sum(), 1e-9))


def compare(u, y, mask, p_model, p_ref, R=1000, aucR=200):
    m = mask & np.isfinite(p_model) & np.isfinite(p_ref) & u.won.notna().values
    if m.sum() < 300:
        return None
    yy, pm, pr = y[m], p_model[m], p_ref[m]
    b = Boot(u.game_date.values[m], R)
    d = ll_vec(yy, pr) - ll_vec(yy, pm)        # positive = model better
    mean, dist = b.mean(d)
    se = dist.std()
    out = {"n": int(m.sum()), "days": int(b.nd), "dll_e4": round(mean * 1e4, 2),
           "lo_e4": round(float(np.quantile(dist, .025)) * 1e4, 2), "hi_e4": round(float(np.quantile(dist, .975)) * 1e4, 2),
           "z": round(float(mean / se), 2) if se > 0 else 0.0,
           "auc": round(auc(yy, pm), 4), "auc_ref": round(auc(yy, pr), 4)}
    if aucR:
        pres = []
        for x in (pm, pr):
            uq, inv = np.unique(x, return_inverse=True)
            pres.append((inv, len(uq)))
        ds = []
        for i in range(aucR):
            w = b.W[i][b.inv]
            ds.append(auc(yy, pm, w, pres[0]) - auc(yy, pr, w, pres[1]))
        out["dauc_lo"] = round(float(np.quantile(ds, .025)), 4)
        out["dauc_hi"] = round(float(np.quantile(ds, .975)), 4)
    return out


OUT = []


def emit(section, row):
    OUT.append((section, row))
    print(section, json.dumps(row, default=str), flush=True)


def evaluate_app_rows(d, u, p_over, tag=None):
    """map unique-leg P(over) back to each app's own rows"""
    key = ["game_date", "player_id", "prop", "line"]
    t = u[key].copy()
    t["p_over"] = p_over
    t["p_ov_mkt"] = u.p_mkt.values
    want = d.line_type == "regular" if POP == "reg" else d.line_type != "regular"
    r = d.loc[want & d.app.isin(["prizepicks", "underdog", "betr", "sleeper", "fliff"]),
              key + ["season", "app", "side", "line_type", "mult", "mult_model", "won"]].copy()
    r["player_id"] = r.player_id.astype("int64")
    r = r.merge(t, on=key, how="inner")
    r = r[r.p_over.notna()].copy()
    r["won"] = r.won.astype(float)
    o = (r.side == "O").values
    r["p"] = np.where(o, r.p_over, 1 - r.p_over)
    r["pm"] = np.where(o, r.p_ov_mkt, 1 - r.p_ov_mkt)
    r["priced"] = r.pm.notna()
    mult = r["mult"].where(r["mult"].notna(), r["mult_model"]).astype(float)
    mm = mult.where(mult > 0).fillna(1.0)
    if tag:                      # second model (every as-of feature): selection matrix on priced legs only
        matrix(r, "priced", tag)
        return
    specs = {"underdog": [("UD_2std_53.45", 0.5345)], "prizepicks": [("PP_3P4F_55.03", 0.5503), ("PP_56F_54.2", 0.542)],
             "betr": [("BETR_5F_54.25", 0.5425)], "sleeper": [("SL_1/mult", None)], "fliff": [("FL_1/mult", None)]}
    for app, sp in specs.items():
        a = r[r.app == app]
        if not len(a):
            continue
        for label, base in sp:
            if base is None:
                be = 1.0 / mult.loc[a.index]
            elif app == "betr":
                be = pd.Series(base, index=a.index)
            else:
                be = base / (mult.loc[a.index] if POP == "alt" else mm.loc[a.index])
            for season, ix in a.groupby("season").groups.items():
                days = a.loc[ix].game_date.nunique()
                for who, col in [("model", "p"), ("market", "pm"), ("model_priced", "p")]:
                    for margin in [0.0, 0.02, 0.04]:
                        sel = a.loc[ix]
                        s = sel[(sel[col] > be.loc[ix] + margin) & sel.won.notna()]
                        if who == "model_priced":
                            s = s[s.priced]
                        row = {"app": app, "season": season, "rule": label, "by": who, "margin": margin,
                               "n": int(len(s)), "per_day": round(len(s) / max(days, 1), 2)}
                        if len(s):
                            hit = s.won.mean()
                            row.update(hit=round(float(hit), 4), mean_pred=round(float(s[col].mean()), 4),
                                       mean_breakeven=round(float(be.loc[s.index].mean()), 4),
                                       priced_share=round(float(s.priced.mean()), 3))
                            per = s.groupby("game_date").won.agg(["sum", "count"])
                            W = RNG.multinomial(len(per), np.ones(len(per)) / len(per), size=1000)
                            dist = (W @ per["sum"].values) / (W @ per["count"].values)
                            row.update(lo=round(float(np.quantile(dist, .025)), 4),
                                       hi=round(float(np.quantile(dist, .975)), 4))
                        emit("threshold", row)
    # owner matrix: per prop and side, top N a day
    for pool in ["all", "priced"]:
        matrix(r, pool)


def matrix(r, pool, tag=""):
    NS = [1, 2, 3, 5, 7, 10, 15, 20]
    D = 1000
    m = r[r.app.isin(["prizepicks", "underdog"])].copy()
    if pool == "priced":
        m = m[m.priced].copy()
    pool = pool + tag
    m["pmk"] = np.where(m.priced, (m.pm.fillna(0.5) / 0.025).round(), -1)
    m["jit"] = RNG.random(len(m))
    ck = ["app", "season", "prop", "side"]
    m = m.sort_values(ck + ["game_date", "p", "jit"], ascending=[True] * 5 + [False, True])
    m["rk"] = m.groupby(ck + ["game_date"]).cumcount() + 1
    m["rk_m"] = m.assign(x=m.pm.fillna(-1)).sort_values(
        ck + ["game_date", "x", "jit"], ascending=[True] * 5 + [False, True]).groupby(ck + ["game_date"]).cumcount() + 1
    g = m[m.won.notna()]
    pool_day = g.groupby(ck + ["game_date"]).won.agg(["sum", "count"])
    pool_pk = g.groupby(ck + ["game_date", "pmk"]).won.agg(["sum", "count"])
    cells = []
    for N in NS:
        sel = g[g.rk <= N]
        mk = g[(g.rk_m <= N) & g.priced].groupby(ck).won.agg(["mean", "count"])
        k = sel.groupby(ck + ["game_date"]).size().rename("k").reset_index()
        k = k.join(pool_day, on=ck + ["game_date"])
        k2 = sel.groupby(ck + ["game_date", "pmk"]).size().rename("k").reset_index()
        k2 = k2.join(pool_pk, on=ck + ["game_date", "pmk"])
        stats = sel.groupby(ck).agg(hit=("won", "mean"), n=("won", "size"), p=("p", "mean"),
                                    days=("game_date", "nunique"), priced=("priced", "mean"))
        draws = {}
        for name, kk in [("any", k), ("samepx", k2)]:
            W = kk["sum"].astype(int).values
            T = kk["count"].astype(int).values
            K = kk.k.astype(int).values
            H = RNG.hypergeometric(W, T - W, K, size=(D, len(kk)))
            for c, ix in kk.groupby(ck).indices.items():
                draws[(name, c)] = H[:, ix].sum(1) / K[ix].sum()
        for c, s in stats.iterrows():
            a, b = draws[("any", c)], draws[("samepx", c)]
            be = 0.5345 if c[0] == "underdog" else 0.5503
            cells.append({"app": c[0], "season": c[1], "prop": c[2], "side": c[3], "N": N, "n": int(s.n),
                          "priced_share": round(float(s.priced), 3), "days": int(s.days), "hit": round(float(s.hit), 4),
                          "model_p": round(float(s.p), 4),
                          "mkt_rank_hit": round(float(mk.loc[c, "mean"]), 4) if c in mk.index else None,
                          "placebo": round(float(a.mean()), 4),
                          "plc_p": round(float((1 + (a >= s.hit - 1e-9).sum()) / (D + 1)), 4),
                          "samepx_placebo": round(float(b.mean()), 4),
                          "samepx_p": round(float((1 + (b >= s.hit - 1e-9).sum()) / (D + 1)), 4), "be": be, "_dr": a})
    idx = {}
    for c in cells:
        idx.setdefault((c["app"], c["prop"], c["side"], c["N"]), {})[c["season"]] = c
    pairs = [v for v in idx.values() if "2025-26" in v and "2026-27" in v
             and v["2025-26"]["n"] >= 100 and v["2026-27"]["n"] >= 50]
    two = ["2025-26", "2026-27"]
    real = {"cells_tested": len(pairs)}
    both_be = [v for v in pairs if all(v[s]["hit"] > v[s]["be"] for s in two)]
    both_p = [v for v in pairs if all(v[s]["plc_p"] < .05 for s in two)]
    both = [v for v in both_be if v in both_p]
    real.update(above_be_both=len(both_be), beat_placebo_both=len(both_p), both_conditions=len(both),
                beat_samepx_both=sum(all(v[s]["samepx_p"] < .05 for s in two) for v in pairs))
    if pairs:
        sim = np.zeros(D)
        for v in pairs:
            sim += (v["2025-26"]["_dr"] > v["2025-26"]["be"]) & (v["2026-27"]["_dr"] > v["2026-27"]["be"])
        real.update(above_be_both_under_placebo_mean=round(float(sim.mean()), 1),
                    above_be_both_under_placebo_p95=float(np.quantile(sim, .95)))
    emit("matrix_summary", {"pool": pool, **real})
    for v in both_be:
        for s in ["2024-25"] + two:
            if s in v:
                emit("matrix_hold", {"pool": pool, **{k: x for k, x in v[s].items() if k != "_dr"}})
    for c in cells:
        OUT.append(("matrix_all", {"pool": pool, **{k: x for k, x in c.items() if k != "_dr"}}))


def main():
    try:
        import lightgbm as lgb
    except Exception:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "lightgbm"], check=True)
        import lightgbm as lgb
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    d = load_legs(conn)
    ref = main_lines(d)
    u = unique_legs(d[d.line_type != "regular"] if POP == "alt" else d)
    log("unique legs", len(u), "graded", int(u.won.notna().sum()), "priced", round(float(u.p_mkt.notna().mean()), 3))
    u = load_signals(conn, u)
    u = load_old(conn, u)
    conn.close()
    u, X, G = build_features(u, ref)
    log("features", X.shape[1])
    priced, ppud = u.p_mkt.notna().values, ((u.has_prizepicks + u.has_underdog) > 0).values
    if POP == "reg":
        pops = [("priced", priced), ("unpriced_ppud", ~priced & ppud), ("unpriced_other", ~priced & ~ppud)]
    else:
        pops = [("priced", priced), ("unpriced", ~priced)]
    all_p = np.full(len(u), np.nan)
    all_p2 = np.full(len(u), np.nan)
    for pname, pm in pops:
        run = f"{POP}_{pname}"
        v = u[pm].reset_index(drop=True)
        Xv = X[pm].reset_index(drop=True)
        if v.won.notna().sum() < 3000:
            continue
        emit("population", {"run": run, "rows": len(v), "graded": int(v.won.notna().sum()),
                            "over_rate": round(float(v.won.mean()), 4)})
        for f in X.columns:
            cov = float(np.isfinite(Xv[f].values).mean())
            OUT.append(("coverage", {"run": run, "feature": f, "nonnull": round(cov, 3)}))
        # ladder position for alternates goes into the reference itself
        ref_feats = ["_z"]
        Xv["_z"] = logit(v.base_p.values.astype(float))
        if POP == "alt":
            Xv["_ladder"] = Xv["gap_xapp_med"]
            ref_feats.append("_ladder")
        if pname != "priced":
            # no market price: the reference already knows prop and line-size base rates
            low = (v.line.values <= 1.5).astype(float)
            for f in FAMS:
                isf = (v.family.values == f).astype(float)
                for nm, val in [("_f_" + f, isf), ("_low_" + f, isf * low)]:
                    Xv[nm] = val.astype(np.float32)
                    ref_feats.append(nm)
            Xv["_logline"] = np.log(np.maximum(v.line.values, 0.5)).astype(np.float32)
            ref_feats.append("_logline")
        wf = WF(v, Xv)
        y = wf.y
        base = v.base_p.values.astype(float)
        P = periods(v)
        p_ref, _ = wf.lr(ref_feats)
        for per, m in P.items():
            c = compare(v, y, m, p_ref, base, aucR=0)
            if c:
                emit("reference_vs_raw_market", {"run": run, "period": per, **c})
        famv = v.family.values
        for gname, feats in G.items():
            feats = [f for f in feats if not (pname != "priced" and f.endswith("_vs_cons"))]
            p, coefs = wf.lr(ref_feats + feats)
            for per, m in P.items():
                c = compare(v, y, m, p, p_ref, aucR=200 if per in ("pre(2024-12..2026-09)", "2026-27_holdout") else 0)
                if c:
                    emit("group", {"run": run, "group": gname, "period": per, **c})
            for a in ["prizepicks", "underdog", "sleeper", "betr", "fliff"]:
                for per in ["pre(2024-12..2026-09)", "2026-27_holdout"]:
                    c = compare(v, y, P[per] & (v["has_" + a].values == 1), p, p_ref, R=500, aucR=0)
                    if c:
                        OUT.append(("group_by_app", {"run": run, "group": gname, "app": a, "period": per, **c}))
            for fam in sorted(set(famv)):
                for per in ["pre(2024-12..2026-09)", "2026-27_holdout"]:
                    c = compare(v, y, P[per] & (famv == fam), p, p_ref, R=500, aucR=0)
                    if c:
                        OUT.append(("group_by_family", {"run": run, "group": gname, "family": fam, "period": per, **c}))
            if coefs:
                for f in coefs[-1]:
                    if f == "icpt" or f.startswith("_"):
                        continue
                    vals = np.array([c_[f] for c_ in coefs if f in c_])
                    sg = np.sign(np.median(vals))
                    OUT.append(("coef", {"run": run, "group": gname, "feature": f, "folds": len(vals),
                                         "same_sign": round(float((np.sign(vals) == sg).mean()), 2),
                                         "median_std_coef": round(float(np.median(vals)), 4),
                                         "last_std_coef": round(float(vals[-1]), 4)}))
            log(run, gname, "done")
        # survivors decided on pre-holdout folds only; old hp and referee are not provably as-of
        surv = [r["group"] for s, r in OUT if s == "group" and r["run"] == run and r["period"].startswith("pre")
                and r["lo_e4"] > 0 and r["group"] not in ("k_old_hp", "i_referee")]
        if STAGE == "sample":
            surv = ["a_line_vs_form", "c_books"]
        emit("survivors", {"run": run, "groups": surv})
        drop_u = lambda f: pname != "priced" and f.endswith("_vs_cons")
        everything = [f for g, fs in G.items() if g not in ("k_old_hp", "i_referee") for f in fs if not drop_u(f)]
        sfe = [f for g in surv for f in G[g] if not drop_u(f)]
        finals = {"ref_only": p_ref}
        for nm, feats in [("surv", sfe), ("all", everything)]:
            if not feats:
                continue
            p, _ = wf.lr(ref_feats + feats)
            finals["lr_" + nm] = wf.recal(p)
            pf, _ = wf.lr(ref_feats + feats, freeze=True)
            finals["lr_" + nm + "_frozen"] = pf
            pg, imp = wf.gbm(ref_feats + feats, lgb)
            finals["gbm_" + nm] = wf.recal(pg)
            if imp:
                tot = sum(imp.values()) or 1
                emit("gbm_importance", {"run": run, "set": nm, "top": {k: round(float(x / tot), 3) for k, x in
                                                                       sorted(imp.items(), key=lambda t: -t[1])[:15]}})
            log(run, "final", nm)
        for a in ["surv", "all"]:
            if f"lr_{a}" in finals:
                finals["blend_" + a] = expit((logit(finals[f"lr_{a}"]) + logit(finals[f"gbm_{a}"])) / 2)
        for nm, p in finals.items():
            for per, m in P.items():
                c = compare(v, y, m, p, base, aucR=200 if per in ("2025-26", "2026-27_holdout") else 0)
                if c:
                    emit("final_vs_market", {"run": run, "model": nm, "period": per, **c})
                c = compare(v, y, m, p, p_ref, aucR=0)
                if c and nm != "ref_only":
                    OUT.append(("final_vs_ref", {"run": run, "model": nm, "period": per, **c}))
        # chosen model: survivors blend if it exists (chosen by rule, not by holdout)
        choice = "blend_surv" if "blend_surv" in finals else "ref_only"
        best = finals[choice]
        emit("chosen", {"run": run, "model": choice})
        for per in ["2025-26", "2026-27_holdout"]:
            m = P[per] & np.isfinite(best) & v.won.notna().values
            if m.sum() < 300:
                continue
            q = pd.qcut(pd.Series(best[m]).rank(method="first"), 10, labels=False)
            for i in range(10):
                k = (q == i).values
                emit("calibration", {"run": run, "period": per, "decile": i + 1, "n": int(k.sum()),
                                     "pred": round(float(best[m][k].mean()), 4), "hit": round(float(y[m][k].mean()), 4),
                                     "mkt": round(float(base[m][k].mean()), 4)})
        all_p[np.where(pm)[0]] = best
        all_p2[np.where(pm)[0]] = finals.get("blend_all", p_ref)
        save(run + ("_sample" if STAGE == "sample" else ""))
    # app-level evaluation on both populations together
    evaluate_app_rows(d, u, all_p)
    evaluate_app_rows(d, u, all_p2, tag="_allfeat")
    save(f"{POP}_app" + ("_sample" if STAGE == "sample" else ""))
    log("done")


def save(run):
    global OUT
    if WRITE and OUT:
        with psycopg.connect(os.environ["DATABASE_URL"]) as c, c.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_resid_out (run text, section text, ord int, data jsonb)")
            cur.execute("DELETE FROM nba_research.x2_resid_out WHERE run=%s", (run,))
            with cur.copy("COPY nba_research.x2_resid_out (run,section,ord,data) FROM STDIN") as cp:
                for i, (s, r) in enumerate(OUT):
                    cp.write_row((run, s, i, json.dumps(r, default=float)))
        log("saved", run, len(OUT))
    OUT = []


if __name__ == "__main__":
    main()
