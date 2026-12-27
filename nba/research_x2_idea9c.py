#!/usr/bin/env python3
"""X2 IDEA9C: the last untested ideas (N1 arena scorekeeper, N3 preseason prior, N4 previous-game overtime, N5 history vs tonight's defenders,
N6 league over-rate carry-over; N2/N7 ran as local replays of SLATE8, code in the doc appendix). Research only, paper only, NBA.
Reads nba_research / nba_stats / nba_team and nba/data; writes only nba_research.x2_idea9c_out.
Builder and settlement = research_x2_slate8 / slate7 / settle (imported, not edited).
Run: nba-research-run.yml script=research_x2_idea9c.py  env PARTS=n1,n3,n4,n5,n6,over  NPERM=60."""
import glob, io, itertools, json, math, os, sys, time
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate8 as S8, research_x2_slate7 as S7  # noqa: E402

T0 = time.time()
PARTS = os.environ.get("PARTS", "n1,n3,n4,n5,n6,over").split(",")
NPERM = int(os.environ.get("NPERM", "60"))
APPS = ["underdog", "prizepicks", "sleeper", "fliff", "betr"]
OUT = []
def log(*a): print(f"[{time.time()-T0:5.0f}s]", *a, flush=True)
def emit(sec, **r):
    OUT.append((sec, json.dumps(S7.clean(r)))); print("#" + sec, json.dumps(S7.clean(r)), flush=True)

ALIAS = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "3-pt_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl",
         "blocks": "blk", "blocked_shots": "blk", "turnovers": "tov", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "pts_rebs": "pr", "pts_asts": "pa",
         "rebs_asts": "ra", "pts_rebs_asts": "pra", "pra": "pra", "stocks": "stocks", "blks_stls": "stocks", "fantasy_points": "fantasy",
         "fantasy_score": "fantasy", "double_double": "dd", "triple_double": "td", "fga": "fga", "fg_attempted": "fga", "fgm": "fgm", "fg_made": "fgm",
         "fta": "fta", "ftm": "ftm", "oreb": "oreb", "dreb": "dreb", "offensive_rebounds": "oreb", "defensive_rebounds": "dreb",
         "personal_fouls": "pf", "two_pointers_made": "fg2m", "two_pointers_attempted": "fg2a", "two_pointers_attempts": "fg2a",
         "1h_pts_+_rebs_+_asts": "period", "points_q1": "period", "rebounds_q1": "period", "assists_q1": "period", "points_h1": "period", "pra_h1": "period"}

# ------------------------------------------------------------------ load
def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as cp:
        for x in cp: b.write(bytes(x))
    b.seek(0); return pd.read_csv(b, low_memory=False)

def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET max_parallel_workers_per_gather=0"); c.execute("SET statement_timeout='900s'")
    return c

def load_legs(c):
    months = [r[0] for r in c.execute("SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_research.x2_legs ORDER BY 1").fetchall()]
    L = []
    for m in months:
        a, z = f"{m}-01", str(pd.Period(m, "M") + 1) + "-01"
        rng = lambda t: f"{t}game_date>='{a}' AND {t}game_date<'{z}'"
        x = q(c, f"""SELECT l.game_date d, l.app, l.player_id pid, l.name_key nk, l.prop, l.line, l.side, coalesce(l.mult,1) mult, l.won, l.void::int vd,
          l.p_mkt, l.team, l.opp, l.is_home::int ih
          FROM nba_research.x2_legs l
          WHERE {rng('l.')} AND l.app IN ('prizepicks','underdog','betr','sleeper','fliff') AND l.line>0 AND l.is_alt IS NOT TRUE AND l.playable IS NOT FALSE
            AND l.defect IS NULL AND coalesce(l.special,0) IN (0,5) AND coalesce(l.side_status,1)=1 AND l.prediction_market IS NOT TRUE AND l.player_id IS NOT NULL
            AND (l.line_type='regular' OR (l.app='underdog' AND l.line_type IN ('higher_payout','lower_payout')))""")
        s = q(c, f"""SELECT s.app, s.game_date d, n.name_key nk, p.prop, s.line, s.side::text side, s.p_win FROM nba_research.x2_final2_scores s
          JOIN nba_research.x2_final2_names n USING (nk_id) JOIN nba_research.x2_final2_props p USING (prop_id) WHERE s.app IN (0,1,2,3,4) AND {rng('s.')}""")
        s["app"] = s.app.map(dict(enumerate(["prizepicks", "underdog", "sleeper", "betr", "fliff"])))
        K = ["d", "app", "nk", "prop", "lk", "side"]
        for y in (x, s): y["lk"] = (y.line.astype(float) * 100).round().astype("int64")
        x = x.merge(s.drop(columns="line").drop_duplicates(K), on=K, how="left").drop(columns="lk")
        L.append(x)
        log("legs", m, len(x), int(x.p_win.notna().sum()))
    L = pd.concat(L, ignore_index=True)
    L["d"] = L.d.astype(str).str[:10]
    w = L.won.map({"t": 1.0, "f": 0.0, True: 1.0, False: 0.0, 1: 1.0, 0: 0.0})
    L["won"] = w.where(L.vd.fillna(0) == 0)
    L = L.drop_duplicates(["d", "app", "pid", "prop", "line", "side"])
    L["pid"] = L.pid.astype("int64")
    L["st"] = L.prop.map(ALIAS).fillna("other")
    return L

def load_logs(c):
    G = q(c, """SELECT nba_player_id pid, game_date d, season, game_id, matchup, min, pts, reb, ast, stl, blk, tov, fga, fgm, fg3m, fg3a, fta, oreb
      FROM nba_stats.player_game_log WHERE nba_player_id IS NOT NULL""")
    TG = q(c, "SELECT game_id, game_date d, season, matchup, min, ast, fgm, fga, fg3a, blk, stl, reb, tov, pts FROM nba_team.team_game_log WHERE game_date>='2023-10-01'")
    for x in (G, TG):
        x["d"] = x.d.astype(str).str[:10]; x["gid"] = x.game_id.astype(str).str.split(".").str[0].str.lstrip("0")
        x["team"] = x.matchup.str[:3]; x["home"] = x.matchup.str.contains(" vs").astype(int); x["opp"] = x.matchup.str[-3:]
    G["pid"] = G.pid.astype("int64")
    return G.sort_values(["pid", "d"]).reset_index(drop=True), TG.sort_values(["d", "gid"]).reset_index(drop=True)

# ------------------------------------------------------------------ N1 arena scorekeeper factor (as-of, home arena totals vs same team's road games)
def feat_n1(L, G, TG):
    g = TG.groupby("gid").agg(d=("d", "first"), season=("season", "first"), ast=("ast", "sum"), fgm=("fgm", "sum"), fga=("fga", "sum"), fg3a=("fg3a", "sum"),
                             blk=("blk", "sum"), stl=("stl", "sum"), reb=("reb", "sum"), tov=("tov", "sum"), pts=("pts", "sum"))
    h = TG[TG.home == 1].drop_duplicates("gid").set_index("gid")
    g["H"] = h.team; g["A"] = h.opp; g = g.dropna(subset=["H"]).sort_values("d")
    ha = TG[TG.home == 1].drop_duplicates("gid").set_index("gid"); aw = TG[TG.home == 0].drop_duplicates("gid").set_index("gid")
    for s in ("ast", "blk", "stl", "reb"):
        g["h_" + s] = ha[s]; g["a_" + s] = aw[s]
    g["fga2"] = g.fga - g.fg3a; g["miss"] = g.fga - g.fgm; g["one"] = 1.0
    stats = [("ast_raw", "ast", "one"), ("blk_raw", "blk", "one"), ("stl_raw", "stl", "one"), ("reb_raw", "reb", "one"), ("pts_raw", "pts", "one"),
             ("ast_rate", "ast", "fgm"), ("blk_rate", "blk", "fga2"), ("stl_rate", "stl", "tov"), ("reb_rate", "reb", "miss"),
             ("ast_homecredit", "h_ast", "one"), ("ast_viscredit", "a_ast", "one"), ("blk_homecredit", "h_blk", "one"), ("stl_homecredit", "h_stl", "one")]
    season_no = {s: i for i, s in enumerate(sorted(g.season.unique()))}
    hist = {}   # team -> list of (season_no, is_home, row dict)
    rows = []
    cols = sorted({x for s in stats for x in s[1:]})
    recs = g[["d", "season", "H", "A"] + cols].to_dict("index")
    by_day = g.groupby("d").groups
    for d in sorted(by_day):
        for gid in by_day[d]:
            r = recs[gid]; sn = season_no[r["season"]]; T = r["H"]; prior = hist.get(T, [])
            out = dict(gid=gid)
            acc = np.zeros((2, len(stats), 2)); n = np.zeros(2)
            for psn, ishome, pr in prior:
                wgt = {0: 1.0, 1: 0.5, 2: 0.25}.get(sn - psn, 0.0)
                if not wgt: continue
                n[ishome] += wgt
                acc[ishome, :, 0] += wgt * np.array([pr[s[1]] for s in stats]); acc[ishome, :, 1] += wgt * np.array([pr[s[2]] for s in stats])
            if n.min() >= 8:
                ne = min(n)
                for i, s in enumerate(stats):
                    ratio = (acc[1, i, 0] / acc[1, i, 1]) / (acc[0, i, 0] / acc[0, i, 1])
                    out["F_" + s[0]] = (ne * ratio + 20) / (ne + 20)
            rows.append(out)
        for gid in by_day[d]:
            r = recs[gid]; sn = season_no[r["season"]]
            hist.setdefault(r["H"], []).append((sn, 1, r)); hist.setdefault(r["A"], []).append((sn, 0, r))
    F = pd.DataFrame(rows).set_index("gid")
    names = [s[0] for s in stats if "F_" + s[0] in F.columns]
    # per player-game: tonight's arena, change vs the player's last 10 arenas, own recent arenas
    P = G[["pid", "d", "gid", "home", "team", "opp"]].join(F, on="gid")
    for s in names:
        c = "F_" + s
        P["rec_" + s] = P.groupby("pid")[c].transform(lambda x: x.shift(1).rolling(10, min_periods=5).mean())
        P["chg_" + s] = P[c] - P["rec_" + s]
    stat_of = {"ast": "ast", "pa": "ast", "blk": "blk", "stl": "stl", "stocks": "blk", "reb": "reb", "pr": "reb", "ra": "ast", "pra": "reb", "oreb": "reb",
               "dreb": "reb", "dd": "ast", "pts": "pts", "fg3m": "pts", "fantasy": "ast"}
    U = L[["d", "pid", "st"]].drop_duplicates().merge(P, on=["d", "pid"], how="inner")
    U = U[U.st.isin(stat_of)]
    for kind, col in [("tonight_raw", "F_{}_raw"), ("tonight_rate", "F_{}_rate"), ("change_raw", "chg_{}_raw"), ("change_rate", "chg_{}_rate"),
                      ("recent_rate", "rec_{}_rate"), ("homecredit", "F_{}_homecredit"), ("viscredit", "F_{}_viscredit")]:
        v = np.full(len(U), np.nan)
        for st, fam in stat_of.items():
            c = col.format(fam)
            if c not in U.columns: c = col.format(fam).replace("_rate", "_raw")
            if c in U.columns:
                m = (U.st == st).values; v[m] = U[c].values[m]
        U["f_" + kind] = v
    for kind in ("tonight_rate", "change_rate"):
        U["f_" + kind + "_athome"] = U["f_" + kind].where(U.home == 1); U["f_" + kind + "_away"] = U["f_" + kind].where(U.home == 0)
    feats = [c for c in U.columns if c.startswith("f_")]
    top = F["F_ast_rate"].groupby(g.H).last().sort_values()
    emit("n1_meta", games=len(F), ast_rate_factor_lowest=top.head(3).round(3).to_dict(), highest=top.tail(3).round(3).to_dict(),
         sd={s: float(F["F_" + s].std()) for s in names})
    return U[["d", "pid", "st"] + feats], feats

# ------------------------------------------------------------------ N3 preseason minutes / usage vs carry-over (Oct-Nov only)
def feat_n3(L, G):
    pre = []
    for f in sorted(glob.glob(os.path.join(HERE, "data", "nba_preseason_logs_*.json"))):
        j = json.load(open(f)); x = pd.DataFrame(j["records"]); x["season"] = j["meta"]["season"]; pre.append(x)
    pre = pd.concat(pre); pre.columns = [c.lower() if c != "PLAYER_ID" else "pid" for c in pre.columns]
    pre = pre[pre["min"] > 0].sort_values(["pid", "game_date"])
    emit("n3_meta", preseason_rows={k: int(v) for k, v in pre.groupby("season").size().items()})
    keys = ["min", "pts", "reb", "ast", "fg3m", "fga", "fta", "tov", "stl", "blk"]
    def agg(x):
        s = x[keys].sum(); n = len(x)
        o = {k + "_pm": s[k] / s["min"] for k in keys[1:]}
        o["mpg"] = s["min"] / n; o["last2"] = x["min"].tail(2).mean(); o["use"] = (s["fga"] + .44 * s["fta"] + s["tov"]) / s["min"]; o["n"] = n
        return o
    P = {(int(p), s): agg(x) for (p, s), x in pre.groupby(["pid", "season"])}
    prev = {"2024-25": "2023-24", "2025-26": "2024-25", "2026-27": "2025-26"}
    g = G[G["min"] > 0]
    C = {(int(p), s): agg(x.tail(25)) for (p, s), x in g.groupby(["pid", "season"])}
    U = L[L.d.str[5:7].isin(["10", "11"])][["d", "pid", "st"]].drop_duplicates()
    st2 = {"pts": ["pts"], "reb": ["reb"], "ast": ["ast"], "fg3m": ["fg3m"], "stl": ["stl"], "blk": ["blk"], "tov": ["tov"], "fga": ["fga"],
           "fta": ["fta"], "pr": ["pts", "reb"], "pa": ["pts", "ast"], "ra": ["reb", "ast"], "pra": ["pts", "reb", "ast"], "stocks": ["stl", "blk"]}
    rows = []
    for d, pid, st in U.itertuples(index=False):
        season = f"{d[:4]}-{int(d[2:4])+1}"
        a = P.get((pid, season)); b = C.get((pid, prev.get(season)))
        o = dict(d=d, pid=pid, st=st)
        o["f_no_preseason"] = float(a is None)
        if a is not None and b is not None and b["n"] >= 10:
            o["f_dmin"] = a["mpg"] - b["mpg"]; o["f_dmin_last2"] = a["last2"] - b["mpg"]; o["f_duse"] = a["use"] - b["use"]
            o["f_dopp"] = a["mpg"] * a["use"] - b["mpg"] * b["use"]
            ks = st2.get(st)
            if ks:
                rb = sum(b[k + "_pm"] for k in ks)
                if rb > 0:
                    o["f_drate"] = sum(a[k + "_pm"] for k in ks) / rb - 1
                    o["f_dproj"] = sum(a[k + "_pm"] for k in ks) * a["last2"] / (rb * b["mpg"]) - 1
        elif a is not None and b is None:
            o["f_rookie_premin"] = a["mpg"]
        rows.append(o)
    U = pd.DataFrame(rows)
    return U, [c for c in U.columns if c.startswith("f_")]

# ------------------------------------------------------------------ N4 previous game went to overtime
def feat_n4(L, G, TG):
    med = TG["min"].median(); thr = med + (20 if med > 100 else 4); thr2 = med + (45 if med > 100 else 9)
    tot = TG.groupby("gid")["min"].max(); ot = set(tot[tot >= thr].index); ot2 = set(tot[tot >= thr2].index)
    g = G[G["min"] > 0].copy()
    g["prev_d"] = g.groupby(["pid", "season"]).d.shift(1); g["prev_gid"] = g.groupby(["pid", "season"]).gid.shift(1)
    g["prev_min"] = g.groupby(["pid", "season"])["min"].shift(1)
    g["avg"] = g.groupby(["pid", "season"])["min"].transform(lambda x: x.shift(1).expanding(3).mean())
    T = TG[["team", "season", "d", "gid"]].sort_values(["team", "d"]).copy()
    T["tp"] = T.groupby(["team", "season"]).gid.shift(1); T["tpd"] = T.groupby(["team", "season"]).d.shift(1)
    tm = {(r.d, r.team): (r.tp, r.tpd) for r in T.itertuples()}
    U = L[["d", "pid", "st"]].drop_duplicates().merge(g[["d", "pid", "team", "opp", "prev_d", "prev_gid", "prev_min", "avg"]], on=["d", "pid"])
    U = U[U.prev_gid.notna()].copy()
    d1 = (pd.to_datetime(U.d) - pd.to_timedelta(1, "D")).dt.strftime("%Y-%m-%d")
    U["ot"] = U.prev_gid.isin(ot); U["ot2x"] = U.prev_gid.isin(ot2); U["b2b"] = U.prev_d == d1
    hi = U.avg >= 28; hp = U.prev_min >= 36
    U["f_ot_all"] = U.ot.astype(float); U["f_ot_highmin"] = U.ot.astype(float).where(hi); U["f_ot_lowmin"] = U.ot.astype(float).where(~hi & U.avg.notna())
    U["f_ot_b2b"] = (U.ot & U.b2b).astype(float).where(U.b2b); U["f_ot_b2b_high"] = (U.ot & U.b2b).astype(float).where(U.b2b & hi)
    U["f_ot_norest"] = U.ot.astype(float).where(~U.b2b); U["f_ot_played40"] = (U.ot & (U.prev_min >= 40)).astype(float).where(U.ot | ~hp)
    U["f_ot_prevmin36"] = (U.ot & hp).astype(float).where((U.ot & hp) | ~U.ot); U["f_2ot"] = U.ot2x.astype(float).where(U.ot2x | ~U.ot)
    for name, col in (("f_team_ot", "team"), ("f_opp_ot", "opp")):
        v = []
        for r in U[["d", col]].itertuples(index=False):
            x = tm.get((r[0], r[1])); v.append(float(x[0] in ot) if x and isinstance(x[0], str) else np.nan)
        U[name] = v
    emit("n4_meta", median_team_min=float(med), ot_games=len(ot), games=len(tot), share=len(ot) / len(tot),
         legs_after_ot=int(U.ot.sum()), legs_after_ot_b2b=int((U.ot & U.b2b).sum()), player_games_ot_b2b=int(U[["d", "pid", "ot", "b2b"]].drop_duplicates().pipe(lambda x: (x.ot & x.b2b).sum())))
    feats = [c for c in U.columns if c.startswith("f_")]
    return U[["d", "pid", "st"] + feats], feats

# ------------------------------------------------------------------ N5 history vs tonight's likely defenders (per-game matchup tracking)
def feat_n5(L, G):
    cols = ["GAME_DATE", "gameId", "teamId", "personIdDef", "personIdOff", "matchupMinutesSort", "playerPoints", "matchupFieldGoalsAttempted",
            "matchupFieldGoalsMade", "matchupThreePointersMade", "matchupAssists", "matchupTurnovers"]
    M = []
    for f in sorted(glob.glob(os.path.join(HERE, "data", "nba_matchups_pergame_20??_??_20??-??.json"))):
        j = json.load(open(f)); ix = [j["columns"].index(c) for c in cols]
        M.append(pd.DataFrame([[r[i] for i in ix] for r in j["rows"]], columns=cols))
    M = pd.concat(M); M.columns = ["d", "gid", "tid", "D", "O", "sec", "pts", "fga", "fgm", "fg3m", "ast", "tov"]
    M["d"] = M.d.astype(str).str[:10]; M["min"] = M.sec.astype(float) / 60
    emit("n5_meta", matchup_rows=len(M), games=int(M.gid.nunique()), first=M.d.min(), last=M.d.max())
    K = ["min", "pts", "fga", "fgm", "fg3m", "ast", "tov"]
    g = G[G["min"] > 0]
    games = g.groupby(["team", "d"]).pid.apply(list)
    U = L[["d", "pid", "st"]].drop_duplicates().merge(g[["d", "pid", "opp"]], on=["d", "pid"])
    need = U[["d", "pid", "opp"]].drop_duplicates().sort_values("d")
    opp_last = {}
    for (t, d), pl in games.items():
        opp_last.setdefault(t, []).append((d, pl))
    import bisect
    Md = {d: x for d, x in M.groupby("d")}
    mdays = sorted(Md); mi = 0; pair = {}; tot = {}; res = {}
    for d, x in need.groupby("d"):
        while mi < len(mdays) and mdays[mi] < d:
            y = Md[mdays[mi]]
            for r, o, dd in zip(y[K].values, y.O.values, y.D.values):
                k = (o, dd)
                if k in pair: pair[k] += r
                else: pair[k] = r.astype(float).copy()
                if o in tot: tot[o] += r
                else: tot[o] = r.astype(float).copy()
            mi += 1
        for _, pid, opp in x.itertuples(index=False):
            h = opp_last.get(opp)
            if not h or pid not in tot or tot[pid][0] < 100: continue
            i = bisect.bisect_left([z[0] for z in h], d) - 1
            if i < 0: continue
            defs = [pair[(pid, q_)] for q_ in h[i][1] if (pid, q_) in pair]
            if not defs: continue
            A = np.array(defs); base = tot[pid][1:] / tot[pid][0]
            prim = A[np.argmax(A[:, 0])]; allm = A.sum(0)
            res[(d, pid)] = (prim[0], (prim[1:] + 10 * base) / (prim[0] + 10) / np.maximum(base, 1e-9) - 1, allm[0],
                             (allm[1:] + 20 * base) / (allm[0] + 20) / np.maximum(base, 1e-9) - 1)
    emit("n5_cover", player_games=len(need), with_history=len(res), median_primary_minutes=float(np.median([v[0] for v in res.values()])),
         primary_ge10min=int(sum(v[0] >= 10 for v in res.values())))
    st_ix = {"pts": [0], "pra": [0, 4], "pr": [0], "pa": [0, 4], "fga": [1], "fgm": [2], "fg3m": [3], "ast": [4], "ra": [4], "tov": [5], "fantasy": [0, 4], "dd": [0]}
    rows = []
    for d, pid, st in U[["d", "pid", "st"]].itertuples(index=False):
        v = res.get((d, pid)); ix = st_ix.get(st)
        if v is None or ix is None: continue
        o = dict(d=d, pid=pid, st=st, f_primary=float(np.mean(v[1][ix])), f_allopp=float(np.mean(v[3][ix])),
                 f_primary_pts=float(v[1][0]), f_primary_fga=float(v[1][1]))
        if v[0] >= 10: o["f_primary10"] = o["f_primary"]
        if v[2] >= 30: o["f_allopp30"] = o["f_allopp"]
        rows.append(o)
    U = pd.DataFrame(rows)
    return U, [c for c in U.columns if c.startswith("f_")]

# ------------------------------------------------------------------ residual screen (shared by N1, N3, N4, N5)
STG = {"ALL": None, "pts": ["pts"], "reb": ["reb"], "ast": ["ast"], "fg3m": ["fg3m"], "stl": ["stl"], "blk": ["blk"], "stocks": ["stocks"], "tov": ["tov"],
       "fantasy": ["fantasy"], "pra": ["pra"], "pr": ["pr"], "pa": ["pa"], "ra": ["ra"], "boxD": ["ast", "reb", "blk", "stl", "stocks"],
       "astcombo": ["ast", "pa", "ra"], "rebcombo": ["reb", "pr", "ra", "pra"]}

def periods(n3):
    if n3:
        return dict(dev=("2024-07-01", "2025-06-30"), val=("2025-07-01", "2026-06-30"), test=("2026-07-01", "2027-06-30"))
    return dict(dev=("2024-07-01", "2026-01-31"), val=("2026-02-01", "2026-06-30"), test=("2026-07-01", "2027-06-30"))

def diff(r, x, day, nd):
    """x in {0,1,nan-as -1}. difference of mean residual, day-clustered se."""
    a = x == 1; b = x == 0
    na, nb = a.sum(), b.sum()
    if na < 100 or nb < 100: return None
    ma, mb = r[a].mean(), r[b].mean()
    inf = np.bincount(day[a], (r[a] - ma) / na, nd) - np.bincount(day[b], (r[b] - mb) / nb, nd)
    se = math.sqrt(float((inf * inf).sum()))
    return float(ma - mb), se, int(na), int(nb)

def screen(tag, L, U, feats, seed=1):
    n3 = tag == "n3"
    R = L[L.won.notna() & L.p_win.notna()].merge(U.drop_duplicates(["d", "pid", "st"]), on=["d", "pid", "st"], how="inner")
    R["r"] = R.won - R.p_win.astype(float); R["rm"] = (R.won - R.p_mkt.astype(float)).fillna(R.r)
    emit(tag + "_rows", legs=len(R), by_app_season={f"{a}|{s}": int(v) for (a, s), v in R.groupby(["app", R.d.str[:4]]).size().items()})
    per = periods(n3)
    pools = {"all": R.drop_duplicates(["d", "pid", "st", "line", "side"])}
    for a in APPS: pools[a] = R[R.app == a]
    rng = np.random.default_rng(seed)
    cells = []
    for app, x in pools.items():
        if len(x) < 500: continue
        one = app in ("sleeper", "fliff", "betr")
        P = dict(dev=("2026-07-01", "2026-11-19"), val=None, test=("2026-11-20", "2027-06-30")) if (one and not n3) else per
        if one and n3: continue
        day = pd.factorize(x.d)[0]; nd = int(day.max()) + 1
        unit = pd.factorize(x.d + "|" + x.pid.astype(str) + "|" + x.st)[0]
        d = x.d.values
        inper = {k: (np.zeros(len(x), bool) if v is None else (d >= v[0]) & (d <= v[1])) for k, v in P.items()}
        for f in feats:
            fv = x[f].values.astype(float)
            if np.isfinite(fv).sum() < 400: continue
            vals = fv[np.isfinite(fv) & inper["dev"]]
            if len(vals) < 300: continue
            binary = set(np.unique(vals)) <= {0.0, 1.0}
            lo, hi = (0, 1) if binary else np.quantile(vals, [1 / 3, 2 / 3])
            if not binary and hi <= lo: continue
            code = np.full(len(x), -1, np.int8)
            code[np.isfinite(fv) & (fv >= hi)] = 1; code[np.isfinite(fv) & (fv <= lo)] = 0
            for sg, mem in STG.items():
                ms = np.ones(len(x), bool) if mem is None else x.st.isin(mem).values
                for side in ("O", "U"):
                    m = ms & (x.side.values == side)
                    if m.sum() < 300: continue
                    cells.append(dict(app=app, feat=f, stat=sg, side=side, idx={k: np.flatnonzero(m & v) for k, v in inper.items()},
                                      code=code, r=x.r.values, rm=x.rm.values, day=day, nd=nd, unit=unit, lo=float(lo), hi=float(hi), binary=binary, hasval=P["val"] is not None))
    def ev(c, code, k, col="r"):
        i = c["idx"][k]
        if len(i) < 200: return None
        return diff(c[col][i], code[i], c["day"][i], c["nd"])
    def run(codes, col="r"):
        res = []
        for c, code in zip(cells, codes):
            a = ev(c, code, "dev", col)
            if a is None or a[1] == 0: res.append(None); continue
            z = a[0] / a[1]
            o = dict(z=z, dev=a)
            if abs(z) >= 2:
                v = ev(c, code, "val", col) if c["hasval"] else None
                t = ev(c, code, "test", col)
                o.update(val=v, t=t)
                sg = math.copysign(1, a[0])
                o["pass_val"] = (not c["hasval"]) or (v is not None and v[0] * sg > 0)
                o["hold"] = bool(o["pass_val"] and t is not None and t[0] * sg > 0)
                o["strong"] = bool(o["pass_val"] and t is not None and t[1] > 0 and t[0] * sg / t[1] >= 1.96)
            res.append(o)
        return res
    def stats(res):
        zs = [abs(o["z"]) for o in res if o]
        pv = [o for o in res if o and o.get("pass_val")]
        return dict(maxz=max(zs) if zs else 0, devpass=sum(o is not None and "val" in o for o in res), valpass=len(pv),
                    hold=sum(o["hold"] for o in pv), strong=sum(o["strong"] for o in pv))
    obs = run([c["code"] for c in cells]); so = stats(obs); som = stats(run([c["code"] for c in cells], "rm"))
    # shuffle null: permute the feature across player-day-stat units within season and stat (same permutation for every cell of an app)
    null = []
    keys = {}
    for c in cells:
        k = (c["app"], c["feat"])
        if k not in keys:
            u = c["unit"]; keys[k] = (u, pd.Series(c["code"]).groupby(u).first().values)
    seasons = {}
    for app, x in pools.items():
        if len(x) < 500: continue
        unit = pd.factorize(x.d + "|" + x.pid.astype(str) + "|" + x.st)[0]
        us = (x.d.str[:4].where(x.d.str[5:7] >= "07", (x.d.str[:4].astype(int) - 1).astype(str)) + "|" + x.st).groupby(unit).first().values
        seasons[app] = [np.flatnonzero(us == s) for s in np.unique(us)]
    for p in range(NPERM):
        perm = {}
        for app, groups in seasons.items():
            n = sum(len(g_) for g_ in groups); o = np.arange(n)
            for g_ in groups: o[g_] = rng.permutation(g_)
            perm[app] = o
        cache = {}
        codes = []
        for c in cells:
            k = (c["app"], c["feat"])
            if k not in cache:
                u, first = keys[k]; cache[k] = first[perm[c["app"]]][u]
            codes.append(cache[k])
        null.append(stats(run(codes)))
    nq = {k: [float(np.quantile([n[k] for n in null], qq)) for qq in (.5, .95)] for k in so}
    pn = {k: float((np.array([n[k] for n in null]) >= so[k]).mean()) for k in so}
    emit(tag + "_screen", cells=len(cells), observed=so, observed_vs_pmkt=som, null_median_p95=nq, p_null_ge_obs=pn, nperm=NPERM)
    def row(c, o):
        f = lambda a: None if a is None else [round(a[0], 4), round(a[0] / a[1], 2) if a[1] else 0, a[2], a[3]]
        return dict(app=c["app"], feat=c["feat"], stat=c["stat"], side=c["side"], lo=round(c["lo"], 4), hi=round(c["hi"], 4), dev=f(o["dev"]), val=f(o.get("val")), test=f(o.get("t")))
    good = [(c, o) for c, o in zip(cells, obs) if o and o.get("strong")]
    for c, o in sorted(good, key=lambda z: -abs(z[1]["z"]))[:15]: emit(tag + "_strong", **row(c, o))
    for c, o in sorted([(c, o) for c, o in zip(cells, obs) if o], key=lambda z: -abs(z[1]["z"]))[:8]:
        if "val" not in o: o.update(val=None, t=None)
        emit(tag + "_top", **row(c, o))
    # pooled headline: every feature on all legs of the main stats, all three periods whatever the dev result
    for c, o in zip(cells, obs):
        if o and c["app"] == "all" and c["stat"] in ("ALL", "boxD", "ast", "rebcombo") and (tag != "n5" or c["stat"] != "boxD"):
            f = lambda k: (lambda a: None if a is None else [round(a[0], 4), round(a[0] / a[1], 2) if a[1] else 0, a[2], a[3]])(ev(c, c["code"], k))
            emit(tag + "_head", feat=c["feat"], stat=c["stat"], side=c["side"], dev=f("dev"), val=f("val"), test=f("test"))
    # effects (learned on dev only, pooled apps) for the overlays: (feat, stat, side) -> (effect, lo, hi)
    eff = {}
    for c, o in zip(cells, obs):
        if o and c["app"] == "all" and c["stat"] not in ("ALL", "boxD", "astcombo", "rebcombo"):
            eff[(c["feat"], c["stat"], c["side"])] = (o["dev"][0], c["lo"], c["hi"], abs(o["z"]))
    return eff

# ------------------------------------------------------------------ N6 previous nights' league over rate
def part_n6(L, G):
    x = L[L.won.notna() & L.p_win.notna()].copy()
    x["over"] = np.where(x.side == "O", x.won, 1 - x.won); x["pov"] = np.where(x.side == "O", x.p_win.astype(float), 1 - x.p_win.astype(float))
    x = x.drop_duplicates(["d", "app", "pid", "prop", "line"])
    x["res"] = x.over - x.pov; x["sg"] = x.st.where(x.st.isin(["pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "fantasy"]), "other")
    act = G[["d", "pid", "pts", "reb", "ast"]]
    y = x[x.st.isin(["pts", "reb", "ast"])].merge(act, on=["d", "pid"])
    y["gap"] = (np.where(y.st == "pts", y.pts, np.where(y.st == "reb", y.reb, y.ast)) - y.line) / y.line
    gap = y.groupby("d").gap.median()
    days = sorted(x.d.unique()); nulls = []
    rng = np.random.default_rng(5)
    groups = [(a, s) for a in ["all"] + APPS for s in ["ALL", "pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "fantasy", "other"]]
    lg = x.groupby("d").agg(over=("over", "mean"), res=("res", "mean")).reindex(days); lg["gap"] = gap.reindex(days)
    season = pd.Series([d[:4] if d[5:7] >= "07" else str(int(d[:4]) - 1) for d in days], index=days)
    P = dict(dev=("2024-07-01", "2026-01-31"), val=("2026-02-01", "2026-06-30"), test=("2026-07-01", "2027-06-30"))
    P1 = dict(dev=("2026-07-01", "2026-11-19"), val=None, test=("2026-11-20", "2027-06-30"))
    cells = []
    for app, sg in groups:
        z = x if app == "all" else x[x.app == app]
        z = z if sg == "ALL" else z[z.sg == sg]
        if len(z) < 1500: continue
        day = z.groupby("d").agg(n=("res", "size"), s=("res", "sum"), o=("over", "sum")).reindex(days).fillna(0)
        own = (day.o / day.n.replace(0, np.nan)); ownr = day.s / day.n.replace(0, np.nan)
        for src, ser in [("league_over", lg.over), ("league_res", lg.res), ("league_gap", lg.gap), ("own_over", own), ("own_res", ownr)]:
            for win in (1, 3, 7):
                f = ser.groupby(season).transform(lambda v: v.shift(1).rolling(win, min_periods=max(1, win // 2)).mean())
                cells.append((app, sg, f"{src}_{win}", f.values, day.n.values, day.s.values, app in ("sleeper", "fliff", "betr")))
    dn = np.array(days)
    def eff(f, n, s, m, lo, hi):
        m = m & np.isfinite(f) & (n > 0)
        a = m & (f >= hi); b = m & (f <= lo)
        if a.sum() < 6 or b.sum() < 6: return None
        ma, mb = s[a].sum() / n[a].sum(), s[b].sum() / n[b].sum()
        va = (((s[a] - ma * n[a]) / n[a].sum()) ** 2).sum(); vb = (((s[b] - mb * n[b]) / n[b].sum()) ** 2).sum()
        return float(ma - mb), float(math.sqrt(va + vb)), int(a.sum()), int(b.sum())
    def run(perm=None):
        out = []
        for app, sg, name, f, n, s, one in cells:
            if perm is not None:
                f = f[perm]
            P_ = P1 if one else P
            m = {k: (np.zeros(len(dn), bool) if v is None else (dn >= v[0]) & (dn <= v[1])) for k, v in P_.items()}
            v = f[m["dev"] & np.isfinite(f) & (n > 0)]
            if len(v) < 20: out.append(None); continue
            lo, hi = np.quantile(v, [1 / 3, 2 / 3])
            a = eff(f, n, s, m["dev"], lo, hi)
            if a is None or a[1] == 0: out.append(None); continue
            o = dict(app=app, stat=sg, feat=name, lo=float(lo), hi=float(hi), dev=a, z=a[0] / a[1])
            if abs(o["z"]) >= 2:
                o["val"] = None if one else eff(f, n, s, m["val"], lo, hi); o["t"] = eff(f, n, s, m["test"], lo, hi)
                sgn = math.copysign(1, a[0])
                o["pass_val"] = one or (o["val"] is not None and o["val"][0] * sgn > 0)
                o["hold"] = bool(o["pass_val"] and o["t"] is not None and o["t"][0] * sgn > 0)
                o["strong"] = bool(o["pass_val"] and o["t"] is not None and o["t"][1] > 0 and o["t"][0] * sgn / o["t"][1] >= 1.96)
            out.append(o)
        return out
    def stats(res):
        zs = [abs(o["z"]) for o in res if o]; pv = [o for o in res if o and o.get("pass_val")]
        return dict(maxz=max(zs), devpass=sum(o is not None and "val" in o for o in res), valpass=len(pv), hold=sum(o["hold"] for o in pv), strong=sum(o["strong"] for o in pv))
    obs = run(); so = stats(obs)
    sidx = [np.flatnonzero(season.values == s_) for s_ in np.unique(season.values)]
    for p in range(NPERM):
        o = np.arange(len(dn))
        for g_ in sidx: o[g_] = np.roll(g_, rng.integers(10, len(g_) - 10))     # circular shift keeps the autocorrelation
        nulls.append(stats(run(o)))
    emit("n6_screen", cells=len(cells), days=len(days), observed=so, null_median_p95={k: [float(np.quantile([n[k] for n in nulls], qq)) for qq in (.5, .95)] for k in so},
         p_null_ge_obs={k: float((np.array([n[k] for n in nulls]) >= so[k]).mean()) for k in so}, lag1_autocorr_league_res=float(lg.res.autocorr(1)), lag1_over=float(lg.over.autocorr(1)))
    r3 = lambda a: None if a is None else [round(a[0], 4), round(a[0] / a[1], 2) if a[1] else 0, a[2], a[3]]
    good = sorted([o for o in obs if o and o.get("strong")], key=lambda o: -abs(o["z"]))[:12]
    for o in good: emit("n6_strong", app=o["app"], stat=o["stat"], feat=o["feat"], dev=r3(o["dev"]), val=r3(o.get("val")), test=r3(o.get("t")))
    for o in obs:
        if o and o["app"] == "all" and o["stat"] == "ALL":
            emit("n6_head", feat=o["feat"], dev=r3(o["dev"]), val=r3(o.get("val")), test=r3(o.get("t")))
    # regime filters for the elected sets: trailing features by date
    reg = {}
    for win in (1, 3, 7):
        for src in ("over", "res", "gap"):
            f = lg[src].groupby(season).transform(lambda v: v.shift(1).rolling(win, min_periods=max(1, win // 2)).mean())
            reg[f"{src}_{win}"] = f.to_dict()
    return reg

# ------------------------------------------------------------------ overlays on the elected sets + standalone
SETS = ["UV2", "UVF4r", "F2", "F3", "P5a", "S1"]
def build_sets():
    c = conn()
    udv = S8.raw_udv(c); S8.GR.update(S8.raw_grades(c))
    pools, slate = S8.load("drop", c, udv); c.close()
    return pools, slate, S7.season_days(slate)

def daily(sd, key, pools, slate, days, G=20):
    nm, Z, _ = S8.run([(key, sd)], pools, slate, G, days)
    z = Z["paid"]
    return z["S"][0].mean(0), z["N"][0].mean(0), z["W"][0].mean(0), z["C"][0].mean(0)

WIN = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"), ("dev", "2024-07-01", "2026-01-31"),
       ("val", "2026-02-01", "2026-06-30"), ("H1", "2026-07-01", "2026-11-19"), ("H2", "2026-11-20", "2027-06-30")]
def cmpd(base, new, days):
    """per window: [base ROI, new ROI, diff lo, diff hi, stake ratio, new max drawdown $]."""
    out = {}
    d = np.array(days); rng = np.random.default_rng(3)
    for k, a, b in WIN:
        m = (d >= a) & (d <= b) & (base[0] > 0)
        if m.sum() < 8 or new[0][m].sum() == 0: continue
        ix = rng.integers(0, m.sum(), (2000, m.sum()))
        S0, N0, S1_, N1_ = base[0][m], base[1][m], new[0][m], new[1][m]
        with np.errstate(invalid="ignore", divide="ignore"):
            df = N1_[ix].sum(1) / S1_[ix].sum(1) - N0[ix].sum(1) / S0[ix].sum(1)
        eq = np.cumsum(N1_)
        out[k] = [round(100 * N0.sum() / S0.sum(), 1), round(100 * N1_.sum() / S1_.sum(), 1), round(100 * float(np.nanquantile(df, .025)), 1),
                  round(100 * float(np.nanquantile(df, .975)), 1), round(float(S1_.sum() / S0.sum()), 2), round(float((np.maximum.accumulate(np.maximum(eq, 0)) - eq).max()), 0)]
    return out

def overlay(tag, label, score, pools, slate, days, base, D):
    """score(leg) -> signed effect for the leg (>0 favourable) or None."""
    for k in SETS:
        sd = D[k]; base_pool = pools[sd.pool]
        for mode in ("veto", "veto_strong", "reorder", "reorder2"):
            new = {}
            changed = 0; total = 0
            for d, legs in base_pool.items():
                sc = [score(l) for l in legs]
                if mode.startswith("veto"):
                    thr = -0.01 if mode == "veto" else -0.03
                    keep = [l for l, s in zip(legs, sc) if s is None or s > thr]
                else:
                    w = 1.0 if mode == "reorder" else 3.0
                    if k.startswith("UV"):
                        keep = [l for _, _, l in sorted(((-(PWIN.get((l.d, l.nk, l.prop, l.line), 0.55) + w * (s or 0)) * l.m, i, l) for i, (l, s) in enumerate(zip(legs, sc))), key=lambda z: z[:2])]
                    else:
                        keep = [l for _, _, l in sorted(((i - 100 * w * (s or 0), i, l) for i, (l, s) in enumerate(zip(legs, sc))), key=lambda z: z[:2])]
                total += min(sd.n, len(legs)); changed += len({id(l) for l in legs[:sd.n]} - {id(l) for l in keep[:sd.n]})
                new[d] = keep
            if total == 0 or changed == 0: continue
            pp = dict(pools); pp[sd.pool] = new
            nw = daily(sd, k, pp, slate, days)
            emit(tag + "_overlay", signal=label, set=k, mode=mode, changed=round(changed / total, 3), res=cmpd(base[k], nw, days))

def standalone(tag, label, score, L):
    """each app: top 10 a day by p_win / value / p_mkt with the signal as veto or re-rank; flat leg-return proxy."""
    for app in APPS:
        x = L[(L.app == app) & L.p_win.notna() & L.won.notna() & L.p_mkt.notna()]
        if not len(x): continue
        keys = list(zip(x.d, x.nk, x.prop, x.line, x.side))
        s = np.array([score(ObjLeg(app, *k)) for k in keys], dtype=float)
        if not np.isfinite(s).any(): continue
        for rank in ("p_win", "value", "p_mkt"):
            val = x.p_win.astype(float) if rank == "p_win" else x.p_win.astype(float) * x.mult if rank == "value" else x.p_mkt.astype(float)
            ret = x.won * (x.mult if app in ("sleeper", "fliff") else x.mult / 0.5345) - 1
            t = pd.DataFrame(dict(d=x.d.values, nk=x.nk.values, v=val.values, s=s, ret=ret.values))
            out = {}
            for mode in ("base", "veto", "reorder"):
                y = t if mode != "veto" else t[~(t.s <= -0.01)]
                y = y.assign(v2=y.v + (y.s.fillna(0) if mode == "reorder" else 0)).sort_values(["d", "v2"], ascending=[True, False]).drop_duplicates(["d", "nk"]).groupby("d").head(10)
                out[mode] = {k: [round(100 * float(y.ret[(y.d >= a) & (y.d <= b)].mean()), 1), int(((y.d >= a) & (y.d <= b)).sum())] for k, a, b in WIN if ((y.d >= a) & (y.d <= b)).sum() >= 100}
            emit(tag + "_standalone", signal=label, app=app, rank=rank, leg_roi=out)

class ObjLeg:
    __slots__ = ("app", "d", "nk", "prop", "line", "side")
    def __init__(s, app, d, nk, prop, line, side): s.app, s.d, s.nk, s.prop, s.line, s.side = app, d, nk, prop, line, side

def scorer(U, feat, eff, pidmap):
    """signed effect of this feature on the leg's side, learned on development (pooled apps)."""
    vals = {(d, p, st): v for d, p, st, v in U[["d", "pid", "st", feat]].itertuples(index=False) if v == v}
    def f(l):
        st = ALIAS.get(l.prop); p = pidmap.get(l.nk)
        e = eff.get((feat, st, l.side)); v = vals.get((l.d, p, st))
        if e is None or v is None: return None
        diff_, lo, hi, z = e
        if z < 1: return 0.0
        if lo == 0 and hi == 1: return diff_ if v >= 1 else 0.0
        return diff_ / 2 if v >= hi else -diff_ / 2 if v <= lo else 0.0
    return f

PWIN = {}
def main():
    c = conn(); L = load_legs(c); G, TG = load_logs(c); c.close()
    pidmap = dict(zip(L.nk, L.pid))
    for r in L[L.app == "underdog"][["d", "nk", "prop", "line", "side", "p_win"]].itertuples(index=False):
        if r.side == "U" and r.p_win == r.p_win: PWIN[(r.d, r.nk, r.prop, float(r.line))] = float(r.p_win)
    L["line"] = L.line.astype(float)
    pools = None
    if "over" in PARTS:
        pools, slate, days = build_sets()
        D = S8.sets()
        base = {k: daily(D[k], k, pools, slate, days) for k in SETS}
        for k in SETS:
            emit("base", set=k, res=cmpd(base[k], base[k], days), pool=D[k].pool, first=min(pools[D[k].pool]))
    fs = {"n1": lambda: feat_n1(L, G, TG), "n3": lambda: feat_n3(L, G), "n4": lambda: feat_n4(L, G, TG), "n5": lambda: feat_n5(L, G)}
    if "n6" in PARTS:
        reg = part_n6(L, G); log("n6 screen done")
        if pools is not None:
            devd = [d for d in days if d <= "2026-01-31"]
            for name, f in reg.items():
                v = np.array([f.get(d, np.nan) for d in devd]); v = v[np.isfinite(v)]
                for qq in (.25, .5, .75):
                    thr = float(np.quantile(v, qq))
                    for kind in ("skip_if_above", "skip_if_below"):
                        for k in SETS:
                            b = base[k]
                            keep = np.array([not ((f.get(d, np.nan) > thr) if kind == "skip_if_above" else (f.get(d, np.nan) < thr)) for d in days])
                            nw = tuple(np.where(keep, a, 0.0) for a in b)
                            emit("n6_regime", signal=name, q=qq, kind=kind, set=k, res=cmpd(b, nw, days))
            log("n6 regime done")
        save()
    for tag, fn in fs.items():
        if tag not in PARTS: continue
        U, feats = fn(); log(tag, "features", len(U), feats)
        eff = screen(tag, L, U, feats); log(tag, "screen done"); save()
        if pools is None: continue
        use = [f for f in feats if any(k[0] == f for k in eff)]
        for f in use:
            sc = scorer(U, f, eff, pidmap)
            overlay(tag, f, sc, pools, slate, days, base, D)
            standalone(tag, f, sc, L)
            log(tag, "overlay", f)
        save()
    save()

def save():
    c = conn()
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_idea9c_out (id serial, run text, section text, data jsonb)")
    run = os.environ.get("GITHUB_RUN_ID", "local") + ":" + ",".join(PARTS)
    c.execute("DELETE FROM nba_research.x2_idea9c_out WHERE run=%s", (run,))
    with c.cursor() as cur, cur.copy("COPY nba_research.x2_idea9c_out (run, section, data) FROM STDIN") as cp:
        for s, j in OUT: cp.write_row((run, s, j.replace("NaN", "null")))
    c.close(); log("saved", len(OUT))

if __name__ == "__main__":
    main()
