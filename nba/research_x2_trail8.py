#!/usr/bin/env python3
"""X2 TRAIL8: walk-forward trailing features, alone, layered on baseline v2.2 / f2.1, learned combinations and slips.
Run: nba-research-run.yml script=research_x2_trail8.py [env PARTS=alone,hot,layer,model,slips K=20]. Read-only on inputs; writes only
nba_research.x2_trail8_out. Protocol: development to 2026-01-31, validation to 2026-06-30, test 2026-27 (read many times before by
this project). Sleeper/Fliff exist only in 2026-27: dev to 11-09, validation 11-10..11-30, test from 12-01. Local: DATA_DIR=<folder>."""
import io, json, os, sys, time, traceback
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T0 = time.time()
END = "2026-12-22"
K = int(os.environ.get("K", "20"))
PARTS = os.environ.get("PARTS", "alone,hot,layer,model,slips").split(",")
DATA_DIR = os.environ.get("DATA_DIR")
S = "nba_research."
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]
BIG = 100000
OUT = []
CONN = None
def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), 4)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v
def emit(section, **r):
    OUT.append((section, json.dumps(clean(r))))
def flush():
    global OUT
    if not OUT:
        return
    if DATA_DIR:
        with open(os.path.join(DATA_DIR, "out.jsonl"), "a") as f:
            f.writelines(s + "\t" + d + "\n" for s, d in OUT)
    else:
        import psycopg
        with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
            c.execute(f"CREATE TABLE IF NOT EXISTS {S}x2_trail8_out (id bigserial, section text, data jsonb)")
            secs = sorted({s for s, _ in OUT})
            c.execute(f"DELETE FROM {S}x2_trail8_out WHERE section = ANY(%s)", (secs,))
            with c.cursor() as cur:
                with cur.copy(f"COPY {S}x2_trail8_out (section, data) FROM STDIN") as cp:
                    for s, d in OUT:
                        cp.write_row((s, d))
    log("flushed", len(OUT), sorted({s for s, _ in OUT}))
    OUT = []
# ------------------------------------------------------------------ load
LEGS_SQL = f"""SELECT l.game_date AS d, l.app, l.name_key AS nk, l.prop, l.line, l.side, l.line_type AS ltype, coalesce(l.is_alt,false)::int AS alt,
 l.mult, l.team, l.opp, l.is_home::int AS home, l.game_id, l.player_id AS pid, l.stat_actual AS act, s.status AS st, l.p_mkt,
 l.hr5, l.hr10, l.hr20, l.hr_season, l.mean10, l.sd10, l.min5, l.min10, l.rest_days AS rest, l.b2b::int AS b2b,
 l.side_status AS ss, coalesce(l.special,0) AS sp, coalesce(l.prediction_market,false)::int AS pm, f.p_win AS pw, f.p_base AS pb, f.break_even AS be
FROM {S}x2_legs l JOIN {S}x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key AND s.prop=l.prop
 AND s.line=l.line AND s.side=l.side
LEFT JOIN (SELECT c.game_date, (ARRAY['prizepicks','underdog','sleeper','betr','fliff','fliff_sb','pick6'])[c.app+1] AS app, n.name_key, p.prop,
   c.line, c.side::text AS side, c.p_win, c.p_base, c.break_even FROM {S}x2_final2_scores c JOIN {S}x2_final2_names n USING (nk_id)
   JOIN {S}x2_final2_props p USING (prop_id) WHERE c.app IN (0,1,2,3,4)) f
 ON f.game_date=l.game_date AND f.app=l.app AND f.name_key=l.name_key AND f.prop=l.prop AND f.line=l.line AND f.side=l.side
WHERE l.app IN ('prizepicks','underdog','betr','sleeper','fliff') AND l.line>0 AND l.playable IS NOT FALSE AND l.game_date<='{END}'"""
_COLS = "nba_player_id AS pid, game_id, game_date AS d, matchup, min, pts, reb, ast, fg3m, fg3a, stl, blk, tov, fgm, fga, ftm, fta, oreb, dreb, pf"
LOGS_SQL = f"""SELECT x.*, u.usg_pct AS usg FROM (
 SELECT {_COLS}, player_id AS tpid FROM nba_stats.player_game_log WHERE game_date>='2023-10-01'
 UNION ALL SELECT {_COLS}, player_id AS tpid FROM nba_stats.player_game_log_postseason WHERE game_date>='2023-10-01') x
LEFT JOIN (SELECT player_id, game_id, usg_pct FROM nba_stats.player_game_log_usage
 UNION ALL SELECT player_id, game_id, usg_pct FROM nba_stats.player_game_log_usage_postseason) u ON u.player_id=x.tpid AND u.game_id=x.game_id"""
def pull(name, sql):
    if DATA_DIR:
        return pd.read_csv(os.path.join(DATA_DIR, name + ".csv"), low_memory=False)
    import psycopg
    path = f"/tmp/{name}.csv"
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c:
        c.execute("SET statement_timeout = '2400s'")
        c.execute("SET work_mem = '256MB'")
        c.execute("SET max_parallel_workers_per_gather = 0")
        with c.cursor() as cur, open(path, "wb") as f:
            with cur.copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as cp:
                for b in cp:
                    f.write(b)
    log("pulled", name, os.path.getsize(path) // 10 ** 6, "MB")
    return pd.read_csv(path, low_memory=False)
def load():
    import research_x2_slate7 as S7
    L = pull("legs", LEGS_SQL)
    log("legs", len(L))
    L = L.drop_duplicates(["d", "app", "nk", "prop", "line", "side"]).reset_index(drop=True)
    for c in ("app", "nk", "prop", "side", "ltype", "st", "team", "opp", "d", "game_id"):
        L[c] = L[c].fillna("").astype(str)
    mu = L.mult.astype(float)
    dflt = np.where(L.app == "underdog", .5358 / mu.fillna(1), np.where(L.app.isin(["sleeper", "fliff"]), 1 / mu, .5503))
    L["be"] = L.be.astype(float).fillna(pd.Series(dflt, index=L.index)).fillna(.5503)
    dates = pd.to_datetime(L.d)
    L["day"] = (dates - pd.Timestamp("2023-09-01")).dt.days.astype(np.int64)
    y, m = dates.dt.year, dates.dt.month
    L["season"] = np.where(m >= 9, y, y - 1)
    if DATA_DIR and os.path.exists(os.path.join(DATA_DIR, "disc.csv")):
        D = pd.read_csv(os.path.join(DATA_DIR, "disc.csv"))
    elif not DATA_DIR:
        with_, cols = S7.QUERIES["disc"]
        D = pull("disc", f"{with_} SELECT d_ AS d, nk, prop, line FROM (SELECT game_date AS d_, name_key AS nk, prop, line FROM t) z")
    else:
        D = pd.DataFrame(columns=["d", "nk", "prop", "line"])
    bad = set(zip(D.d.astype(str), D.nk.astype(str), D.prop.astype(str), D.line.astype(float).round(2)))
    pp = L.app.values == "prizepicks"
    L["disc"] = False
    if bad:
        key = zip(L.d[pp], L.nk[pp], L.prop[pp], L.line[pp].astype(float).round(2))
        L.loc[pp, "disc"] = [k in bad for k in key]
    log("discounted PP rows", int(L.disc.sum()))
    main = (L.alt == 0) & L.ltype.isin(["regular", "lower_payout", "higher_payout", "standard"]) & (~L.disc) & \
        np.where(L.app == "prizepicks", L.sp.isin([0, 3]), L.sp == 0)
    new = L.d >= "2026-10-01"
    play = (~new) | ((L.ss == 1) & ((L.app != "underdog") | (L.pm == 0)))
    L["main"] = main
    L["play"] = main & play
    G = pull("logs", LOGS_SQL)
    log("game logs", len(G))
    return L, G, S7
# ------------------------------------------------------------------ walk-forward machinery: every look-up uses events dated strictly before
class Hist:
    """events sorted by (group, day). at(qg, qd) -> index range [lo, hi) of events of group qg dated < qd."""
    def __init__(s, g, day):
        key = np.asarray(g, np.int64) * BIG + np.asarray(day, np.int64)
        s.order = np.argsort(key, kind="stable")
        s.key = key[s.order]
    def at(s, qg, qd):
        base = np.asarray(qg, np.int64) * BIG
        lo = np.searchsorted(s.key, base, "left")
        hi = np.searchsorted(s.key, base + np.asarray(qd, np.int64), "left")
        return lo, hi
    def mean(s, val, lo, hi, n=None, minn=1):
        v = np.asarray(val, float)[s.order]
        ok = np.isfinite(v)
        cs = np.concatenate([[0.0], np.cumsum(np.where(ok, v, 0))])
        cn = np.concatenate([[0], np.cumsum(ok)])
        a = lo if n is None else np.maximum(lo, hi - n)
        c = cn[hi] - cn[a]
        with np.errstate(invalid="ignore", divide="ignore"):
            return np.where(c >= minn, (cs[hi] - cs[a]) / c, np.nan).astype(np.float32), c
    def lag(s, val, lo, hi, k):
        v = np.asarray(val, float)[s.order]
        j = hi - k
        return np.where(j >= lo, v[np.maximum(j, 0)], np.nan)
def codes(*cols):
    """joint integer codes for several frames: codes((a1,b1), (a2,b2)) -> arrays with equal keys equal."""
    n = [len(c[0]) for c in cols]
    allc = [np.concatenate([np.asarray(c[i], dtype=object).astype(str) for c in cols]) for i in range(len(cols[0]))]
    df = pd.DataFrame({i: a for i, a in enumerate(allc)})
    g = df.groupby(list(df.columns), sort=False).ngroup().values.astype(np.int64)
    return np.split(g, np.cumsum(n)[:-1])
def features(L, G):
    F = {}
    Q = L[L.play & (L.st != "N")].reset_index(drop=True)
    E = L[L.main & L.st.isin(["W", "L"])].copy()
    E["y"] = (E.st == "W").astype(float)
    E["res"] = E.y - E.pw.astype(float)                     # result minus the final score's own probability: luck / soft pricing
    E["dist"] = (E.pw.fillna(.5) - .5).abs()
    E = E.sort_values(["app", "d", "nk", "prop", "side", "dist"]).drop_duplicates(["app", "d", "nk", "prop", "side"]).reset_index(drop=True)
    log("query rows", len(Q), "history events", len(E))
    qd, side_u = Q.day.values, (Q.side.values == "U")
    line = Q.line.values.astype(float)
    orient = np.where(side_u, -1.0, 1.0)            # + = the stat going up helps this side
    def hist(qcols, ecols):
        a, b = codes(tuple(Q[c] for c in qcols), tuple(E[c] for c in ecols))
        h = Hist(b, E.day.values)
        lo, hi = h.at(a, qd)
        return h, lo, hi
    def since(h, qcols, lo, w):
        a = codes(tuple(Q[c] for c in qcols), tuple(E[c] for c in qcols))[0]
        return np.maximum(lo, h.at(a, np.maximum(qd - w, 0))[1])
    # (a) leg level: player x prop x side on this app
    h, lo, hi = hist(["app", "nk", "prop", "side"], ["app", "nk", "prop", "side"])
    for n in (3, 5, 10, 15, 20):
        F[f"a_leg_hr{n}"] = h.mean(E.y, lo, hi, n, minn=min(n, 3))[0]
    F["a_leg_hrall"], nall = h.mean(E.y, lo, hi, None, 3)
    F["a_leg_shrunk"] = ((np.nan_to_num(F["a_leg_hrall"]) * nall + 5) / (nall + 10)).astype(np.float32)
    F["a_leg_n"] = nall.astype(np.float32)
    F["a_leg_due"] = F["a_leg_hrall"] - F["a_leg_hr5"]
    ey = E.y.values[h.order]
    g = h.key // BIG
    new = np.concatenate([[True], (g[1:] != g[:-1]) | (ey[1:] != ey[:-1])])
    start = np.maximum.accumulate(np.where(new, np.arange(len(ey)), 0))
    st = (np.arange(len(ey)) - start + 1) * np.where(ey == 1, 1, -1)
    F["a_streak"] = np.where(hi > lo, st[np.maximum(hi - 1, 0)], np.nan).astype(np.float32)
    F["a_prev_hit"] = h.lag(E.y, lo, hi, 1).astype(np.float32)
    acc, cnt = np.zeros(len(Q)), np.zeros(len(Q))
    for k in range(1, 31):
        ln, yy = h.lag(E.line, lo, hi, k), h.lag(E.y, lo, hi, k)
        m = np.abs(ln - line) <= 1.0
        acc += np.where(m, np.nan_to_num(yy), 0); cnt += m
    with np.errstate(invalid="ignore", divide="ignore"):
        F["a_hr_simline"] = np.where(cnt >= 3, acc / cnt, np.nan).astype(np.float32)
    F["a_line_vs_own10"] = (np.where(side_u, 1, -1) * (line - h.mean(E.line, lo, hi, 10, 3)[0])).astype(np.float32)
    # (f) line chasing
    pl, pa = h.lag(E.line, lo, hi, 1), h.lag(E.act, lo, hi, 1)
    sd = np.where(Q.sd10.values > 0.5, Q.sd10.values, np.nan)
    F["f_line_move_for_me"] = (np.where(side_u, 1, -1) * (line - pl)).astype(np.float32)
    F["f_prev_margin"] = (orient * (pa - pl) / sd).astype(np.float32)
    F["f_chase"] = (np.sign(line - pl) * np.sign(pa - pl)).astype(np.float32)
    F["f_fade_move"] = (np.where(side_u, 1, -1) * np.sign(line - pl) * (np.sign(line - pl) * np.sign(pa - pl) > 0)).astype(np.float32)
    F["f_margin5_app"] = np.nanmean(np.vstack([orient * (h.lag(E.act, lo, hi, k) - h.lag(E.line, lo, hi, k)) for k in range(1, 6)]), 0).astype(np.float32) / sd
    # season to date, previous season, calendar window, venue of the board
    h, lo, hi = hist(["app", "nk", "prop", "side", "season"], ["app", "nk", "prop", "side", "season"])
    F["a_season_hr"] = h.mean(E.y, lo, hi, None, 3)[0]
    Q["pseason"] = Q.season - 1
    h, lo, hi = hist(["app", "nk", "prop", "side", "pseason"], ["app", "nk", "prop", "side", "season"])
    F["h_prevseason_hr"] = h.mean(E.y, lo, hi, None, 8)[0]
    LEG = ["app", "nk", "prop", "side"]
    h, lo, hi = hist(LEG, LEG)
    F["h_leg_hr30d"] = h.mean(E.y, since(h, LEG, lo, 30), hi, None, 3)[0]
    F["h_board_freq14d"] = (hi - since(h, LEG, lo, 14)).astype(np.float32)
    F["i_leg_resid10"] = h.mean(E.res, lo, hi, 10, 5)[0]
    F["i_leg_resid40"] = h.mean(E.res, lo, hi, 40, 15)[0]
    F["i_price_vs_hist"] = (Q.pw.values - h.mean(E.pw, lo, hi, 10, 3)[0]).astype(np.float32)
    # date-level aggregates (one value per group and date)
    def daily(name, qcols, ecols, windows=(), days=(), season=False, minn=3, val="y"):
        a, b = codes(tuple(Q[c] for c in qcols), tuple(E[c] for c in ecols))
        A = pd.DataFrame(dict(g=b, day=E.day.values, y=E[val].values)).groupby(["g", "day"], sort=True).y.agg(["sum", "count"]).reset_index()
        h = Hist(A.g.values, A.day.values)
        lo, hi = h.at(a, qd)
        cs = np.concatenate([[0], np.cumsum(A["sum"].values[h.order])])
        cc = np.concatenate([[0], np.cumsum(A["count"].values[h.order])])
        def rate(start, tag):
            n = cc[hi] - cc[start]
            with np.errstate(invalid="ignore", divide="ignore"):
                F[f"{name}_{tag}"] = np.where(n >= minn, (cs[hi] - cs[start]) / n, np.nan).astype(np.float32)
        for w in windows:
            rate(np.maximum(lo, hi - w), f"g{w}")
        for w in days:
            rate(np.maximum(lo, h.at(a, np.maximum(qd - w, 0))[1]), f"d{w}")
        if season:
            rate(np.maximum(lo, h.at(a, (pd.to_datetime((Q.season.astype(str) + "-09-01")) - pd.Timestamp("2023-09-01")).dt.days.values)[1]), "season")
    daily("b_xapp", ["nk", "prop", "side"], ["nk", "prop", "side"], windows=(5, 10, 20), season=True)
    daily("c_player_side", ["nk", "side"], ["nk", "side"], windows=(3, 10), season=True, minn=5)
    daily("c_app_player", ["app", "nk", "side"], ["app", "nk", "side"], windows=(10,), minn=5)
    daily("d_appprop", ["app", "prop", "side"], ["app", "prop", "side"], days=(7, 14, 30), minn=30)
    daily("d_appside", ["app", "side"], ["app", "side"], days=(7, 30), minn=100)
    daily("h_league_propside", ["prop", "side"], ["prop", "side"], days=(7,), minn=50)
    daily("h_team_propside", ["team", "prop", "side"], ["team", "prop", "side"], days=(30,), minn=15)
    daily("h_opp_legs", ["opp", "prop", "side"], ["opp", "prop", "side"], days=(30,), minn=15)
    daily("h_team_side", ["team", "side"], ["team", "side"], windows=(10,), minn=30)
    daily("i_appprop_resid", ["app", "prop", "side"], ["app", "prop", "side"], days=(7, 14, 30), minn=30, val="res")
    daily("i_player_resid", ["nk", "side"], ["nk", "side"], windows=(10,), minn=10, val="res")
    daily("i_xapp_resid", ["nk", "prop", "side"], ["nk", "prop", "side"], windows=(10, 20), val="res")
    # (e, g) game logs
    G = G.dropna(subset=["pid"]).copy()
    G["pid"] = G.pid.astype(np.int64)
    G["day"] = (pd.to_datetime(G.d) - pd.Timestamp("2023-09-01")).dt.days.astype(np.int64)
    G = G.drop_duplicates(["pid", "game_id"]).reset_index(drop=True)
    m = G.matchup.astype(str).str.split()
    G["own"], G["oppab"], G["ishome"] = m.str[0], m.str[-1], (m.str[1] == "vs.").astype(int)
    y, mo = pd.to_datetime(G.d).dt.year, pd.to_datetime(G.d).dt.month
    G["season"] = np.where(mo >= 9, y, y - 1)
    STAT = {"points": G.pts, "rebounds": G.reb, "assists": G.ast, "pra": G.pts + G.reb + G.ast, "pts_reb": G.pts + G.reb,
            "pts_ast": G.pts + G.ast, "reb_ast": G.reb + G.ast, "threes_made": G.fg3m, "threes_attempted": G.fg3a, "steals": G.stl,
            "blocks": G.blk, "stocks": G.stl + G.blk, "turnovers": G.tov, "fgm": G.fgm, "fga": G.fga, "ftm": G.ftm, "fta": G.fta,
            "oreb": G.oreb, "dreb": G.dreb, "personal_fouls": G.pf, "two_pointers_made": G.fgm - G.fg3m,
            "two_pointers_attempted": G.fga - G.fg3a}
    pid = pd.to_numeric(Q.pid, errors="coerce").fillna(-1).astype(np.int64).values
    ph = Hist(G.pid.values, G.day.values)
    plo, phi_ = ph.at(pid, qd)
    mins = G["min"].astype(float).values
    m3, m10 = ph.mean(mins, plo, phi_, 3, 2)[0], ph.mean(mins, plo, phi_, 10, 3)[0]
    F["e_min_trend"] = m3 - m10
    ml = np.vstack([ph.lag(mins, plo, phi_, k) for k in range(1, 11)])
    with np.errstate(invalid="ignore"):
        F["h_min_sd"] = pd.DataFrame(ml.T).std(axis=1).values.astype(np.float32)
    usg = G.usg.astype(float).values
    F["e_usg_trend"] = ph.mean(usg, plo, phi_, 3, 2)[0] - ph.mean(usg, plo, phi_, 15, 5)[0]
    F["h_days_since_game"] = np.minimum(qd - ph.lag(G.day.values, plo, phi_, 1), 30).astype(np.float32)
    F["h_games_14d"] = (phi_ - np.maximum(plo, ph.at(pid, np.maximum(qd - 14, 0))[1])).astype(np.float32)
    keys = ["e_line_vs_l5", "e_line_vs_l10", "e_line_vs_season", "e_line_vs_med10", "e_z10", "h_floor_share", "h_venue_hr", "h_h2h_hr",
            "g_opp_allow10", "g_opp_allow5", "i_cv10", "i_near_miss", "i_rest_hr"]
    for k in keys:
        F[k] = np.full(len(Q), np.nan, np.float32)
    ss = (pd.to_datetime((Q.season.astype(str) + "-09-01")) - pd.Timestamp("2023-09-01")).dt.days.values
    opp_names = pd.Index(sorted(set(G.oppab) | set(Q.opp)))
    for prop, sv in STAT.items():
        ix = np.flatnonzero(Q.prop.values == prop)
        if not len(ix):
            continue
        sv = sv.astype(float).values
        lo, hi, ln, o = plo[ix], phi_[ix], line[ix], orient[ix]
        over = -o                                                   # "line minus form" helps a LESS leg when positive
        l5 = ph.mean(sv, lo, hi, 5, 3)[0]; l10, _ = ph.mean(sv, lo, hi, 10, 5)
        slo = np.maximum(lo, ph.at(pid[ix], ss[ix])[1])
        sm = ph.mean(sv, slo, hi, None, 5)[0]
        lags = np.vstack([ph.lag(sv, lo, hi, k) for k in range(1, 11)])
        nn = np.isfinite(lags).sum(0)
        with np.errstate(invalid="ignore"):
            med = np.where(nn >= 5, pd.DataFrame(lags.T).median(axis=1).values, np.nan)
            sd = pd.DataFrame(lags.T).std(axis=1).values
        with np.errstate(invalid="ignore", divide="ignore"):
            F["i_cv10"][ix] = np.where(l10 > .5, sd / l10, np.nan)
            miss = o * (lags - ln)
            F["i_near_miss"][ix] = np.where(nn >= 5, ((miss < 0) & (miss >= -1)).sum(0) / np.maximum(nn, 1), np.nan)
        F["e_line_vs_l5"][ix] = over * (ln - l5)
        F["e_line_vs_l10"][ix] = over * (ln - l10)
        F["e_line_vs_season"][ix] = over * (ln - sm)
        F["e_line_vs_med10"][ix] = over * (ln - med)
        F["e_z10"][ix] = over * (ln - l10) / np.where(sd > .5, sd, np.nan)
        with np.errstate(invalid="ignore"):
            F["h_floor_share"][ix] = np.where(nn >= 5, (o * (lags - ln) >= np.maximum(.25 * ln, 1)).sum(0) / np.maximum(nn, 1), np.nan)
        # venue split and head to head: share of earlier games on this side of today's line
        home, opp = Q.home.values[ix].astype(float), opp_names.get_indexer(Q.opp.values[ix])
        gv, gopp = G.ishome.values.astype(float), opp_names.get_indexer(G.oppab.values).astype(float)
        vh, vn, hh, hn, rh, rn = (np.zeros(len(ix)) for _ in range(6))
        rq = np.clip(qd[ix] - ph.lag(G.day.values, lo, hi, 1), 1, 3)
        for k in range(1, 101):
            v = ph.lag(sv, lo, hi, k)
            if not np.isfinite(v).any():
                break
            win = np.where(o * (v - ln) > 0, 1.0, 0.0); dec = np.isfinite(v) & (v != ln)
            a = dec & (ph.lag(gv, lo, hi, k) == home) & (k <= 40); b = dec & (ph.lag(gopp, lo, hi, k) == opp)
            vh += win * a; vn += a; hh += win * b; hn += b
            c_ = dec & (k <= 40) & (np.clip(ph.lag(G.day.values, lo, hi, k) - ph.lag(G.day.values, lo, hi, k + 1), 1, 3) == rq)
            rh += win * c_; rn += c_
        with np.errstate(invalid="ignore", divide="ignore"):
            F["h_venue_hr"][ix] = np.where(vn >= 8, vh / vn, np.nan)
            F["h_h2h_hr"][ix] = np.where(hn >= 3, hh / hn, np.nan)
            F["i_rest_hr"][ix] = np.where(rn >= 6, rh / rn, np.nan)
        # opponent allowed, last 10 / 5 games against its season mean
        A = pd.DataFrame(dict(o=opp_names.get_indexer(G.oppab.values), day=G.day.values, season=G.season.values, v=sv))
        A = A.groupby(["o", "season", "day"], sort=True).v.sum().reset_index()
        th = Hist(A.o.values * 10000 + A.season.values, A.day.values)
        a, b = th.at(opp * 10000 + Q.season.values[ix], qd[ix])
        base = th.mean(A.v.values, a, b, None, 8)[0]
        for w, nm in ((10, "g_opp_allow10"), (5, "g_opp_allow5")):
            with np.errstate(invalid="ignore", divide="ignore"):
                F[nm][ix] = o * (th.mean(A.v.values, a, b, w, 5)[0] / base - 1)
    for i in np.random.default_rng(2).choice(np.flatnonzero(np.isfinite(F["a_leg_hr10"]) & np.isfinite(F["e_line_vs_l10"])), 6, replace=False):
        r = Q.iloc[i]
        e = E[(E.app == r.app) & (E.nk == r.nk) & (E["prop"] == r["prop"]) & (E.side == r.side) & (E.day < r.day)].sort_values("day").tail(10)
        g = G[(G.pid == pid[i]) & (G.day < r.day)].sort_values("day").tail(10)
        emit("spot_feature", d=r.d, app=r.app, player=r.nk, prop=r["prop"], side=r.side, line=float(r.line), hr10=float(F["a_leg_hr10"][i]),
             hr10_brute=float(e.y.mean()), last_event=str(e.d.max()), line_vs_l10=float(F["e_line_vs_l10"][i]),
             brute=float((1 if r.side == "U" else -1) * (r.line - STAT[r["prop"]].reindex(G.index)[g.index].mean())) if r["prop"] in STAT else None)
    # line-relative hit rates already stored (certified strictly earlier games), side oriented
    for c in ("hr5", "hr10", "hr20", "hr_season"):
        F["e_" + c] = Q[c].values.astype(np.float32)
    F["e_mean10_vs_line_z"] = (orient * (Q.mean10.values - line) / np.where(Q.sd10.values > .5, Q.sd10.values, np.nan)).astype(np.float32)
    F["e_min5_trend"] = (Q.min5.values - Q.min10.values).astype(np.float32)
    F = {k: np.asarray(v, np.float32) for k, v in F.items()}
    log("features", len(F), "coverage", {k: round(float(np.isfinite(v).mean()), 2) for k, v in F.items()})
    return Q, F
# ------------------------------------------------------------------ evaluation frame
PER = ("dev", "val", "test")
def periods(Q):
    two = Q.app.isin(["prizepicks", "underdog", "betr"]).values
    d = Q.d.values.astype(str)
    p = np.where(two, np.where(d <= "2026-01-31", 0, np.where(d <= "2026-06-30", 1, 2)),
                 np.where(d <= "2026-11-09", 0, np.where(d <= "2026-11-30", 1, 2)))
    return p.astype(np.int8)
def profit_matrix(Q):
    """column 0 real profit per 1 unit at the leg's break-even; 1..K outcomes shuffled within day x app x side x p_win bucket."""
    st = Q.st.values
    y = np.where(st == "W", 1, np.where(st == "L", 0, -1))
    be = Q.be.values.astype(float)
    b = np.nan_to_num(Q.pw.values.astype(float), nan=-1)
    grp = codes((Q.d, Q.app, Q.side, (np.floor(b / .03)).astype(int).astype(str)))[0]
    Y = np.zeros((len(Q), K + 1), np.float32)
    base = np.argsort(grp, kind="stable")
    rng = np.random.default_rng(8)
    for k in range(K + 1):
        yy = y
        if k:
            sh = np.lexsort((rng.random(len(Q)), grp))
            yy = np.empty_like(y); yy[base] = y[sh]
        Y[:, k] = np.where(yy == 1, 1 / be - 1, np.where(yy == 0, -1.0, 0.0))
    return Y, y
def boot(profit, day, B=2000):
    if len(profit) < 20:
        return (np.nan, np.nan)
    u, inv = np.unique(day, return_inverse=True)
    s, n = np.bincount(inv, profit), np.bincount(inv)
    ix = np.random.default_rng(5).integers(0, len(u), (B, len(u)))
    return tuple(np.quantile(s[ix].sum(1) / n[ix].sum(1), [.025, .975]))
FAM = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes", "pra": "combo", "pts_reb": "combo",
       "pts_ast": "combo", "reb_ast": "combo", "steals": "defence", "blocks": "defence", "stocks": "defence"}
def app_keys(Q):
    """prizepicks = half-point lines (live rule); prizepicks_w = whole lines allowed."""
    half = np.abs(Q.line.values - np.round(Q.line.values)) > 1e-6
    out = {"prizepicks": (Q.app.values == "prizepicks") & half, "prizepicks_w": Q.app.values == "prizepicks"}
    for a in APPS[1:]:
        out[a] = Q.app.values == a
    return out
HITF = ("hr", "shrunk", "near_miss", "xapp", "player", "appprop", "appside", "league", "team", "opp_legs", "prev_hit", "floor")
def bins_of(name, v, dev):
    ok = np.isfinite(v)
    if name in ("a_streak",):
        edges = [-99, -4.5, -2.5, -1.5, 0, 1.5, 2.5, 4.5, 99]
    elif name in ("a_prev_hit", "f_chase", "f_fade_move"):
        edges = [-9, -.5, .5, 9]
    elif any(t in name for t in HITF) and not name.startswith("c_app_player_g_x"):
        lo = np.nanquantile(v[ok & dev], .02) if (ok & dev).any() else 0
        if lo > .3 and np.nanquantile(v[ok & dev], .98) < .7:      # market-wide rates sit near one half: use quantiles
            edges = np.unique(np.nanquantile(v[ok & dev], [0, .05, .2, .4, .6, .8, .95, 1]))
        else:
            edges = [-.01, .2, .4, .5, .6, .7, .8, .9 - 1e-6, 1.01]
    else:
        ref = v[ok & dev] if (ok & dev).sum() > 500 else v[ok]
        edges = np.unique(np.quantile(ref, [0, .05, .2, .4, .6, .8, .95, 1])) if len(ref) else [0, 1]
    edges = np.asarray(edges, float).copy()
    edges[0], edges[-1] = -np.inf, np.inf
    b = np.where(ok, np.searchsorted(edges, np.nan_to_num(v), "right") - 1, -1)
    return np.clip(b, -1, len(edges) - 2), edges
def part_alone(Q, F, Y, y, per):
    keys = app_keys(Q)
    fam = Q.prop.map(FAM).fillna("other").values
    day = Q.day.values
    graded = y >= 0
    tested = 0
    null = np.zeros(K)
    passed = 0
    sides = np.asarray(Q.side.values, dtype=str)
    fam = np.asarray(fam, dtype=str)
    fmask = {f_: fam == f_ for f_ in ("points", "rebounds", "assists", "threes", "combo", "defence", "other")}
    CELLS = []
    for app, am in keys.items():
        for side in ("U", "O"):
            base_ix = np.flatnonzero(am & (sides == side) & graded)
            CELLS.append((app, side, "ALL", base_ix))
            CELLS += [(app, side, f_, base_ix[fm_[base_ix]]) for f_, fm_ in fmask.items()]
    for name, v in F.items():
        b, edges = bins_of(name, v, per == 0)
        for app, side, fm, cix in CELLS:
                    ix = cix[b[cix] >= 0]
                    if len(ix) < 300:
                        continue
                    nb = len(edges) - 1
                    code = b[ix] * 3 + per[ix]
                    n = np.bincount(code, minlength=nb * 3).reshape(nb, 3)
                    sums = np.stack([np.bincount(code, Y[ix, k], minlength=nb * 3).reshape(nb, 3) for k in range(K + 1)], 2)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        roi = sums / n[:, :, None]
                    need = np.array([200, 60, 60])
                    ok = (n >= need).all(1)
                    good = ok[:, None] & (roi > 0).all(1)
                    tested += int(ok.sum())
                    passed += int(good[:, 0].sum())
                    null += good[:, 1:].sum(0)
                    for i in np.flatnonzero(ok):
                        keep = good[i, 0] or (fm == "ALL")
                        if not keep:
                            continue
                        r = dict(feature=name, app=app, side=side, fam=fm, lo=edges[i], hi=edges[i + 1], passes=bool(good[i, 0]))
                        for p, pn in enumerate(PER):
                            sel = ix[(b[ix] == i) & (per[ix] == p)]
                            r[pn] = [int(n[i, p]), float(np.mean(y[sel] == 1)), float(roi[i, p, 0])]
                            if good[i, 0]:
                                r[pn + "_ci"] = list(boot(Y[sel, 0], day[sel]))
                        emit("alone", **r)
    emit("alone_meta", cells_tested=tested, passed_all_three=passed, null_mean=float(null.mean()), null_p95=float(np.quantile(null, .95)),
         features=len(F))
    log("alone: tested", tested, "passed", passed, "null", null.mean(), np.quantile(null, .95))
def part_hot(L, Q, F, Y, y, per):
    """the owner's claim: legs that hit 90-100% when on board. The next appearance is always out of sample."""
    keys = app_keys(Q)
    seas = Q.season.values
    for app, am in keys.items():
        for side in ("U", "O"):
            base = am & (Q.side.values == side) & (y >= 0)
            for hname, nname in (("a_leg_hrall", "a_leg_n"), ("a_season_hr", "a_leg_n"), ("a_leg_hr10", "a_leg_n"), ("a_leg_hr20", "a_leg_n"), ("b_xapp_season", "a_leg_n")):
                for mn in (8, 12, 20):
                    for thr in (.8, .9, 1.0):
                        m = base & (F[hname] >= thr - 1e-6) & (F[nname] >= mn)
                        ix = np.flatnonzero(m)
                        if not len(ix):
                            emit("hot", app=app, side=side, rate=hname, min_app=mn, thr=thr, n=0)
                            continue
                        r = dict(app=app, side=side, rate=hname, min_app=mn, thr=thr, n=len(ix), players=int(Q.nk.values[ix].astype(str).size and len(set(Q.nk.values[ix]))),
                                 past_rate=float(np.mean(F[hname][ix])), next_hit=float(np.mean(y[ix] == 1)), roi=float(Y[ix, 0].mean()),
                                 ci=list(boot(Y[ix, 0], Q.day.values[ix])), rand_hit=float(np.mean(y[base] == 1)))
                        for s in (2024, 2025, 2026):
                            z = ix[seas[ix] == s]
                            r[f"s{s}"] = [len(z), float(np.mean(y[z] == 1)) if len(z) else None, float(Y[z, 0].mean()) if len(z) else None]
                        emit("hot", **r)
    # any line type, goblins included (hit rate only: goblin payouts are modelled)
    E = L[L.st.isin(["W", "L"]) & ((L.d < "2026-10-01") | (L.ss == 1))].copy()
    E["y"] = (E.st == "W").astype(float)
    E["kind"] = np.where(E.sp == 1, "goblin", np.where(E.sp == 2, "demon", np.where(E.alt == 1, "alt", "main")))
    g = codes((E.app, E.nk, E.prop, E.side, E.kind))[0]
    D = pd.DataFrame(dict(g=g, day=E.day.values, y=E.y.values)).groupby(["g", "day"], sort=True).y.mean().reset_index()
    h = Hist(D.g.values, D.day.values)
    lo, hi = h.at(g, E.day.values)
    for W, nm in ((None, "all"), (10, "last10"), (20, "last20")):
        r_, c_ = h.mean(D.y.values, lo, hi, W, 1)
        E["r"], E["c"] = r_, c_
        for mn in (8, 12, 20):
            if W and mn > W:
                continue
            for thr in (.8, .9, 1.0):
                z = E[(E.c >= mn) & (E.r >= thr - 1e-6)]
                for (app, side, kind), q in z.groupby(["app", "side", "kind"]):
                    emit("hot_any", app=app, side=side, kind=kind, window=nm, min_dates=mn, thr=thr, n=len(q), past=float(q.r.mean()),
                         next_hit=float(q.y.mean()), mkt=float(q.p_mkt.mean()), hit_24=float(q.y[q.season == 2024].mean()),
                         hit_25=float(q.y[q.season == 2025].mean()), hit_26=float(q.y[q.season == 2026].mean()))
    log("hot done")
def cond(F, specs):
    m = True
    for name, sg, thr in specs:
        v = F[name]
        m = m & ((v >= thr) if sg > 0 else (v <= thr))
    return m
def apply_spec(P, spec, F, Z, rv):
    if spec[0] == "mask":
        return P.select(cond(F, spec[1]))
    _, name, w = spec
    return P.select(order=np.log(np.clip(rv[P.ix], 1e-3, None)) + w * Z[name][1][P.ix])
# ------------------------------------------------------------------ layering on the rankers
NS = (5, 10, 20, 30, 40)
class Pool:
    """legs of one app x side sorted by (day, ranker desc); select() = filter, one leg per player, keep ranks < max N."""
    def __init__(s, idx, score, day, player, per):
        o = np.lexsort((-score, day[idx]))
        ix = idx[o]; dd = day[ix]
        ix = ix[np.arange(len(ix)) - np.searchsorted(dd, dd, "left") < 500]       # best 500 legs a day are enough for 40 players
        s.ix = ix; s.day = day[s.ix]; s.key = s.day.astype(np.int64) * BIG + player[s.ix]
    def select(s, mask=None, order=None):
        ix, day, key = s.ix, s.day, s.key
        if order is not None:
            o = np.lexsort((-order, day)); ix, day, key = ix[o], day[o], key[o]
        if mask is not None:
            m = mask[ix]; ix, day, key = ix[m], day[m], key[m]
        _, first = np.unique(key, return_index=True)
        first.sort()
        ix, day = ix[first], day[first]
        if not len(ix):
            return ix, ix
        rank = np.arange(len(ix)) - np.searchsorted(day, day, "left")
        return ix, rank
def ranker_values(Q, extra):
    be = Q.be.values.astype(float)
    R = {"base": Q.pb.values.astype(float), "win": Q.pw.values.astype(float), "val": Q.pw.values / be, "baseval": Q.pb.values / be}
    R.update(extra)
    return R
def stats(sel, Y, per):
    """-> n[3], roi[3, K+1]"""
    p = per[sel]
    n = np.bincount(p, minlength=3)
    roi = np.full((3, K + 1), np.nan)
    for i in range(3):
        if n[i]:
            roi[i] = Y[sel[p == i]].sum(0) / n[i]
    return n, roi
class Search:
    def __init__(s, Y, per, day, y):
        s.Y, s.per, s.day, s.y = Y, per, day, y
        s.tested, s.picked = {}, {}
        s.null_pick, s.null_conf = np.zeros(K), np.zeros(K)
        s.n_pick = s.n_conf = 0
        s.null_best = np.full(K + 1, -9.0)
        s.best = {}
    def judge(s, sel, base_roi, tag, need):
        """choose on development (roi>0 and > base+1pt), confirm on validation (roi>0, > base), then read the test period."""
        n, roi = stats(sel, s.Y, s.per)
        if n[0] < need[0] or n[1] < need[1]:
            return None
        s.tested[tag["kind"]] = s.tested.get(tag["kind"], 0) + 1
        dev = (roi[0] > 0) & (roi[0] > base_roi[0] + .01)
        val = dev & (roi[1] > 0) & (roi[1] > base_roi[1])
        s.n_pick += int(dev[0]); s.null_pick += dev[1:]
        s.n_conf += int(val[0]); s.null_conf += val[1:]
        score = np.where(val, np.minimum(roi[0], roi[1]), -9.0)
        s.null_best = np.maximum(s.null_best, score)
        return n, roi, bool(dev[0]), bool(val[0])
def rec(sel, rank, N, n, roi, Y, per, day, y, ci=True, **tag):
    r = dict(N=N, **tag)
    s = sel[rank < N]
    for i, pn in enumerate(PER):
        z = s[per[s] == i]
        r[pn] = [int(n[i]), float(np.mean(y[z] == 1) / max(np.mean(y[z] >= 0), 1e-9)) if len(z) else None, float(roi[i, 0]) if n[i] else None]
        if ci:
            r[pn + "_ci"] = list(boot(Y[z, 0], day[z]))
    if ci:
        ndays = max(len(np.unique(day[s])), 1)
        r["per_day"] = len(s) / ndays
    return r
def part_layer(Q, F, Y, y, per, extra):
    keys = app_keys(Q)
    day = Q.day.values
    player = pd.factorize(Q.nk)[0].astype(np.int64)
    R = ranker_values(Q, extra)
    Z = {}
    for name, v in F.items():
        ref = v[(per == 0) & np.isfinite(v)]
        if len(ref) < 500:
            ref = v[np.isfinite(v)]
        if len(ref) < 100:
            continue
        q = np.quantile(ref, [.2, .5, .8])
        z = np.clip(np.nan_to_num((v - ref.mean()) / (ref.std() + 1e-9)), -3, 3).astype(np.float32)
        Z[name] = (q, z)
    srch = Search(Y, per, day, y)
    chosen = []          # (app, side, ranker, N, label, filters)
    for app, am in keys.items():
        for side in ("U", "O"):
            sm = am & (Q.side.values == side)
            for rk, rv in R.items():
                ix = np.flatnonzero(sm & np.isfinite(rv))
                if len(ix) < 1000:
                    continue
                P = Pool(ix, rv[ix], day, player, per)
                sel, rank = P.select()
                base = {}
                for N in NS:
                    n, roi = stats(sel[rank < N], Y, per)
                    base[N] = roi
                    emit("base", **rec(sel, rank, N, n, roi, Y, per, day, y, app=app, side=side, ranker=rk))
                if rk in ("lr", "gbm", "lrval", "gbmval"):
                    continue
                passed_f = []
                need = (150, 50) if app.split("_")[0] in ("prizepicks", "underdog", "betr") else (60, 40)
                def run(sel, rank, label, kind, spec):
                    for N in NS:
                        out = srch.judge(sel[rank < N], base[N], dict(kind=kind), need)
                        if out is None:
                            continue
                        n, roi, dv, vl = out
                        upl = np.nan_to_num(roi[:2, 0] - base[N][:2, 0], nan=-9)
                        if kind == "filter" and dv and N in (5, 10, 20):
                            passed_f.append((float(upl[0]), label, spec))
                        if vl:
                            emit("layer", **rec(sel, rank, N, n, roi, Y, per, day, y, app=app, side=side, ranker=rk, rule=label,
                                                kind=kind, base_dev=float(base[N][0, 0]), base_val=float(base[N][1, 0]),
                                                base_test=float(base[N][2, 0]) if np.isfinite(base[N][2, 0]) else None))
                            chosen.append((float(min(upl[0], upl[1])), float(min(roi[0, 0], roi[1, 0])), app, side, rk, N, label, spec))
                for name, (q, z) in Z.items():
                    for lab, spec in ((f"{name}>=q80", (name, 1, float(q[2]))), (f"{name}>=q50", (name, 1, float(q[1]))),
                                      (f"{name}<=q50", (name, -1, float(q[1]))), (f"{name}<=q20", (name, -1, float(q[0])))):
                        s_, r_ = P.select(cond(F, [spec]))
                        run(s_, r_, lab, "filter", ("mask", [spec]))
                    if rk in ("base", "win", "val"):
                        lv = np.log(np.clip(rv[P.ix], 1e-3, None))
                        for w in (.02, .05, .12):
                            for sg in (1, -1):
                                s_, r_ = P.select(order=lv + sg * w * z[P.ix])
                                run(s_, r_, f"rerank {sg:+d}*{w}*{name}", "rerank", ("order", name, sg * w))
                # two and three way combinations of the filters that passed development
                passed_f.sort(key=lambda t: -t[0])
                top, seen = [], set()
                for u, lab, spec in passed_f:
                    feat = spec[1][0][0]
                    if feat not in seen:
                        seen.add(feat); top.append((lab, spec[1][0]))
                    if len(top) == 12:
                        break
                for i in range(len(top)):
                    for j in range(i + 1, len(top)):
                        two = [top[i][1], top[j][1]]
                        s_, r_ = P.select(cond(F, two))
                        run(s_, r_, f"{top[i][0]} & {top[j][0]}", "pair", ("mask", two))
                        for k2 in range(j + 1, min(len(top), 8)):
                            three = two + [top[k2][1]]
                            s_, r_ = P.select(cond(F, three))
                            run(s_, r_, f"{top[i][0]} & {top[j][0]} & {top[k2][0]}", "triple", ("mask", three))
            log("layer", app, side, "tested", srch.tested, "dev", srch.n_pick, "val", srch.n_conf)
    emit("layer_meta", tested=srch.tested, total=sum(srch.tested.values()), dev_pass=srch.n_pick, dev_null_mean=float(srch.null_pick.mean()),
         dev_null_p95=float(np.quantile(srch.null_pick, .95)), val_pass=srch.n_conf, val_null_mean=float(srch.null_conf.mean()),
         val_null_p95=float(np.quantile(srch.null_conf, .95)), best_min_dev_val=float(srch.null_best[0]),
         null_best_mean=float(srch.null_best[1:].mean()), null_best_p95=float(np.quantile(srch.null_best[1:], .95)))
    # transfer: rules confirmed on PrizePicks / Underdog history applied to the other apps (derived versions)
    seen = set()
    for t in sorted([c for c in chosen if c[2] in ("prizepicks", "underdog") and c[7][0] == "mask"], key=lambda c: -c[0]):
        upl, mn, app, side, rk, N, label, spec = t
        if (side, rk, label) in seen:
            continue
        seen.add((side, rk, label))
        if len(seen) > 40:
            break
        for other in ("betr", "sleeper", "fliff"):
            rv = R[rk]
            ix = np.flatnonzero(keys[other] & (Q.side.values == side) & np.isfinite(rv))
            if len(ix) < 500:
                continue
            P = Pool(ix, rv[ix], day, player, per)
            for N2 in (5, 10, 20):
                s0, r0 = P.select()
                n0, roi0 = stats(s0[r0 < N2], Y, per)
                s_, r_ = apply_spec(P, spec, F, Z, rv)
                n, roi = stats(s_[r_ < N2], Y, per)
                if n.sum() >= 50:
                    emit("transfer", **rec(s_, r_, N2, n, roi, Y, per, day, y, app=other, side=side, ranker=rk, rule=label, from_app=app,
                                           base=[float(x) if np.isfinite(x) else None for x in roi0[:, 0]]))
    log("layer done, confirmed", len(chosen))
    return chosen, player, Z
# ------------------------------------------------------------------ learned combinations, monthly walk-forward
def fit_lr(X, y, off, lam=300.0):
    w = np.zeros(X.shape[1])
    for _ in range(8):
        p = 1 / (1 + np.exp(-np.clip(off + X @ w, -20, 20)))
        g = X.T @ (y - p) - lam * w
        H = (X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        w += step
        if np.abs(step).max() < 1e-5:
            break
    return w
def fit_gbm(B, y, off, rounds=60, depth=3, lr=.05, nb=32, minh=200.0, lam=50.0):
    n, m = B.shape
    F_ = off.copy()
    trees = []
    cols = [B[:, j] for j in range(m)]
    for _ in range(rounds):
        p = 1 / (1 + np.exp(-np.clip(F_, -20, 20)))
        g, h = y - p, p * (1 - p)
        node = np.zeros(n, np.int64)
        splits = []
        for d in range(depth):
            nn = 1 << d
            G0, H0 = np.bincount(node, g, nn), np.bincount(node, h, nn)
            best = [(0.0, 0, nb)] * nn
            for j in range(m):
                c = node * nb + cols[j]
                gl = np.cumsum(np.bincount(c, g, nn * nb).reshape(nn, nb), 1)
                hl = np.cumsum(np.bincount(c, h, nn * nb).reshape(nn, nb), 1)
                gr, hr = G0[:, None] - gl, H0[:, None] - hl
                gain = gl ** 2 / (hl + lam) + gr ** 2 / (hr + lam) - (G0 ** 2 / (H0 + lam))[:, None]
                gain[(hl < minh / 4) | (hr < minh / 4)] = 0
                k = gain.argmax(1)
                for u in range(nn):
                    if gain[u, k[u]] > best[u][0]:
                        best[u] = (gain[u, k[u]], j, k[u])
            sj = np.array([b[1] for b in best]); sk = np.array([b[2] for b in best])
            right = B[np.arange(n), sj[node]] > sk[node]
            node = node * 2 + right
            splits.append((sj, sk))
        leaf = lr * np.bincount(node, g, 1 << depth) / (np.bincount(node, h, 1 << depth) + lam)
        F_ += leaf[node]
        trees.append((splits, leaf))
    return trees
def pred_gbm(trees, B, off):
    F_ = off.copy()
    for splits, leaf in trees:
        node = np.zeros(len(B), np.int64)
        for sj, sk in splits:
            node = node * 2 + (B[np.arange(len(B)), sj[node]] > sk[node])
        F_ += leaf[node]
    return 1 / (1 + np.exp(-np.clip(F_, -20, 20)))
def part_model(Q, F, y):
    pw = np.clip(Q.pw.values.astype(float), .02, .98)
    off = np.log(pw / (1 - pw))
    pb = np.clip(Q.pb.values.astype(float), .02, .98)
    have = np.isfinite(off)
    cols = {"gap_base": np.log(pb / (1 - pb)) - off, "value": pw / Q.be.values - 1, "lpw": off, **F}
    names = list(cols)
    rng = np.random.default_rng(4)
    X = np.zeros((len(Q), len(names) + 7), np.float32)
    B = np.zeros((len(Q), len(names) + 6), np.uint8)
    early = (Q.d.values.astype(str) < "2024-12-01")
    for j, nm in enumerate(names):
        v = np.asarray(cols[nm], float)
        ref = v[early & np.isfinite(v)]
        if len(ref) < 1000:
            ref = v[np.isfinite(v) & (Q.d.values.astype(str) < "2026-01-31")]
        if not len(ref):
            continue
        X[:, j] = np.clip(np.nan_to_num((v - ref.mean()) / (ref.std() + 1e-9)), -3, 3)
        edges = np.unique(np.quantile(ref, np.linspace(0, 1, 31))[1:-1])
        B[:, j] = np.where(np.isfinite(v), 1 + np.searchsorted(edges, np.nan_to_num(v), "right"), 0)
    for k, a in enumerate(["underdog", "betr", "sleeper", "fliff"]):
        X[:, len(names) + k] = B[:, len(names) + k] = (Q.app.values == a)
    X[:, len(names) + 4] = B[:, len(names) + 4] = (Q.side.values == "U")
    B[:, len(names) + 5] = pd.factorize(Q.prop.map(FAM).fillna("other"))[0]
    X[:, len(names) + 5] = np.abs(Q.line.values - np.round(Q.line.values)) < 1e-6
    X[:, len(names) + 6] = 1
    mon = Q.d.str[:7].values.astype(str)
    lrp, gbp = np.full(len(Q), np.nan), np.full(len(Q), np.nan)
    months = [mm for mm in np.unique(mon) if mm >= "2024-12"]
    trees = None
    coef = None
    since = 0
    for mm in months:
        tr = np.flatnonzero((mon < mm) & have & (y >= 0))
        te = np.flatnonzero((mon == mm) & have)
        if len(tr) < 5000 or not len(te):
            continue
        sub = tr if len(tr) <= 300000 else rng.choice(tr, 300000, replace=False)
        coef = fit_lr(X[sub].astype(float), (y[sub] == 1).astype(float), off[sub])
        lrp[te] = 1 / (1 + np.exp(-np.clip(off[te] + X[te] @ coef, -20, 20)))
        if trees is None or since >= 3:
            trees = fit_gbm(B[sub].astype(np.int64), (y[sub] == 1).astype(float), off[sub])
            since = 0
        since += 1
        gbp[te] = pred_gbm(trees, B[te].astype(np.int64), off[te])
        log("model month", mm, len(sub))
    pe = periods(Q)
    ev = np.isfinite(lrp) & np.isfinite(gbp) & (y >= 0)
    for i, pn in enumerate(PER):
        m = ev & (pe == i)
        if not m.any():
            continue
        t = (y[m] == 1).astype(float)
        ll = lambda p: float(-np.mean(t * np.log(np.clip(p, 1e-4, 1)) + (1 - t) * np.log(np.clip(1 - p, 1e-4, 1))))
        for app in APPS + ["ALL"]:
            mm_ = m if app == "ALL" else m & (Q.app.values == app)
            if not mm_.any():
                continue
            t = (y[mm_] == 1).astype(float)
            emit("model_ll", period=pn, app=app, n=int(mm_.sum()), pw=ll(pw[mm_]), lr=ll(lrp[mm_]), gbm=ll(gbp[mm_]))
    if coef is not None:
        nm = names + ["app_ud", "app_betr", "app_sleeper", "app_fliff", "side_u", "whole", "const"]
        order = np.argsort(-np.abs(coef))
        emit("model_coef", top={nm[i]: float(coef[i]) for i in order[:25]})
    return {"lr": lrp, "gbm": gbp, "lrval": lrp / Q.be.values, "gbmval": gbp / Q.be.values}
# ------------------------------------------------------------------ slips
def part_slips(Q, F, Z2, S7, chosen, player, Y, y, per, extra):
    """elect per app x side on development + validation only; then every structure 2-6 with the slate7 builder and official settlement."""
    R = ranker_values(Q, extra)
    keys = app_keys(Q)
    day = Q.day.values
    d_str = Q.d.values.astype(str)
    g_day = {d: int(g) for d, g in Q.groupby("d").game_id.nunique().items()}
    def pools_of(sel, rank, N, app):
        out = {}
        keep = sel[rank < N]
        keep = keep[np.lexsort((rank[rank < N], day[keep]))]
        real = app.split("_")[0]
        for i in keep:
            m = 1.0 if real in ("prizepicks", "betr") else float(Q.mult.values[i])
            if not np.isfinite(m):
                continue
            out.setdefault(d_str[i], []).append(S7.Leg(real, d_str[i], Q.nk.values[i], Q.prop.values[i], Q.line.values[i], Q.side.values[i], m,
                                                       Q.team.values[i], str(Q.game_id.values[i]), Q.st.values[i]))
        return out
    STRUCTS = {"prizepicks": [("power", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (2, 3, 4, 5, 6)],
               "underdog": [("standard", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)],
               "betr": [("perfect", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (2, 3, 4, 5, 6)],
               "sleeper": [("max", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)],
               "fliff": [("max", k) for k in (2, 3, 4, 5, 6)] + [("flex", k) for k in (3, 4, 5, 6)]}
    elected = []
    for app in keys:
        for side in ("U", "O"):
            c = [t for t in chosen if t[2] == app and t[3] == side and t[5] in (5, 10, 20)]
            if c:                                            # best floor of development and validation, and best uplift floor
                a_, b_ = max(c, key=lambda t: t[1]), max(c, key=lambda t: t[0])
                elected += [a_] if (a_[4], a_[5], a_[6]) == (b_[4], b_[5], b_[6]) else [a_, b_]
    combined = {}
    for upl, mn, app, side, rk, N, label, spec in elected:
        real = app.split("_")[0]
        rv = R[rk]
        ix = np.flatnonzero(keys[app] & (Q.side.values == side) & np.isfinite(rv))
        P = Pool(ix, rv[ix], day, player, per)
        variants = [("rule", *apply_spec(P, spec, F, Z2, rv)), ("noFilter", *P.select())]
        rnd = np.random.default_rng(6).random(len(P.ix))
        variants.append(("random", *P.select(order=rnd)))
        for vn, sel, rank in variants:
            pl = pools_of(sel, rank, N, app)
            days = sorted(pl)
            if len(days) < 10:
                continue
            a = days[0]
            days = sorted(d for d in g_day if a <= d <= days[-1])
            if vn == "rule":
                nm_ = f"{app}|{side}"
                k0 = "standard" if real == "underdog" else "max" if real in ("sleeper", "fliff") else "perfect" if real == "betr" else "power"
                _, _, sl, _ = S7.run([(nm_, S7.SetDef("P", N, 2, k0, real))], {"P": pl}, g_day, 1, days[-3:], keep_slips=True)
                for gg, dd, nn, ap, legs, pnl in sl[:1]:
                    emit("slip_sample", d=dd, app=app, side=side, rule=label, pnl=pnl,
                         legs=[[l.nk, l.prop, l.line, l.side, l.m, l.st] for l in legs])
            for structure, k in STRUCTS[real]:
                nm = f"{app}|{side}"
                try:
                    sets = [(nm, S7.SetDef("P", N, k, structure, real))]
                    names, Z, slips, _ = S7.run(sets, {"P": pl}, g_day, 20, days)
                    res = S7.rows("x", vn, names, Z, days, g_day)
                    S7.OUT.clear()
                except Exception as e:
                    emit("slip_err", app=app, side=side, structure=structure, k=k, err=repr(e))
                    continue
                for (era, pr), r in res.items():
                    emit("slips", app=app, side=side, ranker=rk, N=N, rule=label, variant=vn, structure=structure, k=k, period=pr, era=era, **r)
                if vn == "rule" and nm not in combined and k == 2 and structure in ("standard", "max", "power", "perfect"):
                    combined[nm] = (pl, N, k, structure, real)
            log("slips", app, side, vn, label)
    if combined:
        sets = [(n, S7.SetDef(n, v[1], v[2], v[3], v[4])) for n, v in combined.items() if not n.startswith("prizepicks_w")]
        pools = {n: v[0] for n, v in combined.items()}
        days = sorted(d for d in g_day if any(d in p for p in pools.values()))
        names, Z, slips, _ = S7.run(sets, pools, g_day, 20, days)
        res = S7.rows("x", "combined", names, Z, days, g_day, eras=("today",))
        S7.OUT.clear()
        for (era, pr), r in res.items():
            emit("slips", app="ALL", variant="combined", structure="2-pick", period=pr, members=names, **r)
def main():
    L, G, S7 = load()
    Q, F = features(L, G)
    Y, y = profit_matrix(Q)
    per = periods(Q)
    emit("meta", rows=len(Q), features=len(F), by_app=Q.app.value_counts().to_dict(), pw_cover=float(Q.pw.notna().mean()),
         coverage={k: float(np.isfinite(v).mean()) for k, v in F.items()})
    flush()
    extra, chosen, player, Z2 = {}, [], pd.factorize(Q.nk)[0].astype(np.int64), {}
    def guard(name, fn):
        if name not in PARTS:
            return None
        try:
            return fn()
        except Exception:
            traceback.print_exc()
            emit("error_" + name, tb=traceback.format_exc()[-3000:])
        finally:
            flush()
    guard("alone", lambda: part_alone(Q, F, Y, y, per))
    guard("hot", lambda: part_hot(L, Q, F, Y, y, per))
    extra = guard("model", lambda: part_model(Q, F, y)) or {}
    out = guard("layer", lambda: part_layer(Q, F, Y, y, per, extra))
    if out:
        chosen, player, Z2 = out
    guard("slips", lambda: part_slips(Q, F, Z2, S7, chosen, player, Y, y, per, extra))
    log("done")
if __name__ == "__main__":
    main()
