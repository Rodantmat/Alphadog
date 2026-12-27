#!/usr/bin/env python3
"""X2 MOVE9: movement and news as filters on the rankers. Research only, NBA. Writes only nba_research.x2_move9_out.
Run: nba-research-run.yml script=research_x2_move9.py (env REPS, LOCAL not used)."""
import json, math, os, re, sys, time, unicodedata
import multiprocessing as mp
import numpy as np
import pandas as pd
import psycopg

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_slate7 as S7  # noqa: E402

T0 = time.time(); END = "2026-12-25"; REPS = int(os.environ.get("REPS", "200"))
S = "nba_research."
APPS = {"prizepicks": 0, "underdog": 1, "sleeper": 2, "betr": 3, "fliff": 4}
OUT = []


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(sec, **r):
    OUT.append((sec, json.dumps(S7.clean(r))))


conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = '900s'"); conn.execute("SET max_parallel_workers_per_gather = 0")


def q(sql, args=None):
    with conn.cursor() as cur:
        cur.execute(sql, args)
        return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def months(a, b=END):
    for p in pd.period_range(a[:7], b[:7], freq="M"):
        yield str(p.start_time.date()), min(str(p.end_time.date()), b)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", s))


def norm2(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


# ------------------------------------------------------------------ legs
def load_legs():
    out = []
    for app, code in APPS.items():
        start = "2024-10-01" if app in ("prizepicks", "underdog") else "2025-10-01" if app == "betr" else "2026-10-01"
        lt = "('regular','lower_payout','higher_payout')" if app == "underdog" else "('regular')"
        for a, b in months(start):
            if "-07-" in a or "-08-" in a or "-09-" in a:
                continue
            d = q(f"""SELECT l.game_date::text d, l.name_key nk, l.prop, l.line::float8 line, l.side::text side, l.mult::float8 mult, l.team, l.opp,
              l.game_id, l.player_id pid, l.is_home, l.p_mkt::float8 pm, l.min10::float8 min10, l.stat_actual::float8 stat_actual, s.status::text st, f.p_win::float8 pw
              FROM {S}x2_legs l JOIN {S}x2_settle_legs s ON s.game_date=l.game_date AND s.app=l.app AND s.name_key=l.name_key AND s.prop=l.prop
                AND s.line=l.line AND s.side=l.side
              LEFT JOIN {S}x2_final2_names n ON n.name_key=l.name_key LEFT JOIN {S}x2_final2_props p ON p.prop=l.prop
              LEFT JOIN {S}x2_final2_scores f ON f.app=%s AND f.game_date=l.game_date AND f.game_date BETWEEN %s AND %s AND f.nk_id=n.nk_id
                AND f.prop_id=p.prop_id AND f.line=l.line::real AND f.side=l.side
              WHERE l.app=%s AND s.app=%s AND l.game_date BETWEEN %s AND %s AND s.game_date BETWEEN %s AND %s AND l.is_alt IS NOT TRUE
                AND l.line_type IN {lt} AND l.line>0 AND coalesce(l.defect,0)=0 AND l.prediction_market IS NOT TRUE
                AND coalesce(l.side_status,1)=1 AND coalesce(l.special,0) IN {('(0,3)' if app=='prizepicks' else '(0)')}
                AND l.playable IS NOT FALSE""", (code, a, b, app, app, a, b, a, b))
            if len(d):
                d["app"] = app; out.append(d)
        log("legs", app, sum(len(x) for x in out if x.app.iat[0] == app))
    L = pd.concat(out, ignore_index=True).drop_duplicates(["app", "d", "nk", "prop", "line", "side"])
    L = L[L.st.isin(["W", "L", "V", "T"])].copy()
    disc = q(S7.QUERIES["disc"][0].replace(S7.END, END) + " SELECT game_date::text d, name_key nk, prop, line::float8 line FROM t")
    disc["x"] = 1; disc["app"] = "prizepicks"
    L = L.merge(disc.drop_duplicates(["app", "d", "nk", "prop", "line"]), on=["app", "d", "nk", "prop", "line"], how="left")
    L = L[L.x.isna()].drop(columns="x")
    L = L[~((L.app == "prizepicks") & ((L.line % 1) == 0))].reset_index(drop=True)
    return L


# ------------------------------------------------------------------ morning / window boards (2026-27)
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made",
      "player_blocks": "blocks", "player_steals": "steals", "player_blocks_steals": "stocks", "player_points_assists": "pts_ast",
      "player_points_rebounds": "pts_reb", "player_rebounds_assists": "reb_ast", "player_points_rebounds_assists": "pra",
      "player_turnovers": "turnovers"}


def dec(price):
    return np.where(price > 0, 1 + price / 100.0, 1 + 100.0 / np.abs(price))


def load_boards():
    out = []
    for a, b in months("2026-10-20"):
        d = q("""SELECT game_date::text d, bookmaker app, snapshot_label lab, market_key mk, player, side, line::float8 line,
                 price::float8 price, multiplier::float8 mult, fetched_at FROM nba_market.board_snapshots
                 WHERE game_date BETWEEN %s AND %s AND bookmaker IN ('prizepicks','underdog','sleeper','fliff')
                 AND snapshot_label IN ('morning','window','routine') AND market_key = ANY(%s) AND line IS NOT NULL""", (a, b, list(MK)))
        out.append(d); log("boards", a, len(d))
    B = pd.concat(out, ignore_index=True)
    B["prop"] = B.mk.map(MK)
    nm = {p: (norm(p), norm2(p)) for p in B.player.unique()}
    B["nk1"] = B.player.map(lambda p: nm[p][0]); B["nk2"] = B.player.map(lambda p: nm[p][1])
    fl = B.app == "fliff"
    B.loc[fl, "mult"] = dec(B.loc[fl, "price"].astype(float).fillna(-110).values)
    B.loc[B.app == "prizepicks", "mult"] = 1.0
    B["side"] = B.side.str[0].str.upper().replace({"M": "O", "L": "U", "H": "O"})
    K = ["d", "app", "lab", "nk1", "nk2", "prop", "line"]
    H = pulls(B, K + ["fetched_at"])
    B = B[B.lab != "routine"]
    B = B.sort_values("fetched_at").drop_duplicates(K + ["side"], keep="last")
    W = B.pivot_table(index=K, columns="side", values="mult", aggfunc="last").reset_index()
    F = B.groupby(K, as_index=False).fetched_at.max()
    W = W.merge(F, on=K)
    for c in "OU":
        if c not in W:
            W[c] = np.nan
    tgt = np.where(W.app.isin(["sleeper", "fliff"]), 1.8, 1.0)
    W["bal"] = (W.O.fillna(9) - tgt).abs() + (W.U.fillna(9) - tgt).abs()
    W["ns"] = W.O.notna().astype(int) + W.U.notna().astype(int)
    W = W.sort_values(["ns", "bal", "fetched_at"], ascending=[False, True, False]).drop_duplicates(K[:-1])
    return W, H


def pulls(B, K):
    """one main line per app x day x player x prop x pull (the most balanced one)."""
    b = B.assign(tgt=np.where(B.app.isin(["sleeper", "fliff"]), 1.8, 1.0))
    b["bal"] = (b.mult.fillna(9) - b.tgt).abs()
    b = b.sort_values("bal").drop_duplicates([k for k in K if k != "line"])
    return b[["d", "app", "nk1", "nk2", "prop", "line", "fetched_at", "lab"]]


def attach_moves(L):
    B, H = load_boards()
    keys = set(zip(L.app, L.d, L.nk))
    apps = set(L.app) | {"fliff"}
    nk_all = set(L.nk)
    B["nk"] = np.where(B.nk1.isin(nk_all), B.nk1, B.nk2)
    emit("meta", board_rows=len(B), name_match=float(B.nk.isin(nk_all).mean()))
    B = B.drop_duplicates(["d", "app", "lab", "nk", "prop"])
    bk = ["d", "nk", "prop"]
    mor = B[B.lab == "morning"]; win = B[B.lab == "window"]
    mdays = set(zip(mor.app, mor.d)); mpl = set(zip(mor.app, mor.d, mor.nk))
    s = np.where(L.side == "U", 1.0, -1.0)
    n = len(L)
    for c in ("mv_tow", "mv_rel", "dq", "newl", "newp", "pl_tow", "tm_tow", "oth", "sb_q", "sb_tow"):
        L[c] = np.nan

    def prob(o, u, side):
        io, iu = 1 / o, 1 / u
        return np.where(side == "U", iu, io) / (io + iu)
    tow_by_app = {}
    for app in ("prizepicks", "underdog", "sleeper"):
        a = L.app == app
        m = L.loc[a, bk + ["line", "side", "mult"]].merge(mor[mor.app == app][bk + ["line", "O", "U"]].rename(columns={"line": "ml"}), on=bk, how="left")
        sa = s[a.values]
        tow = -sa * (m.line - m.ml).values
        L.loc[a, "mv_tow"] = tow
        L.loc[a, "mv_rel"] = tow / np.maximum(m.line.values, 1)
        hasd = np.array([(app, d) in mdays for d in m.d])
        L.loc[a, "newl"] = np.where(hasd, m.ml.isna().astype(float), np.nan)
        L.loc[a, "newp"] = np.where(hasd, np.array([0.0 if (app, d, k) in mpl else 1.0 for d, k in zip(m.d, m.nk)]), np.nan)
        if app != "prizepicks":
            w = m[bk + ["line", "side"]].merge(win[win.app == app][bk + ["line", "O", "U"]], on=bk + ["line"], how="left")
            same = (m.line == m.ml).values
            L.loc[a, "dq"] = np.where(same, prob(w.O.values, w.U.values, m.side.values) - prob(m.O.values, m.U.values, m.side.values), np.nan)
        # app line move per player/prop (window main - morning main), for other-app and player/team features
        mm = win[win.app == app][bk + ["line"]].merge(mor[mor.app == app][bk + ["line"]].rename(columns={"line": "ml"}), on=bk)
        mm["mv"] = mm.line - mm.ml; mm["app"] = app
        tow_by_app[app] = mm
    mm = pd.concat(tow_by_app.values(), ignore_index=True)
    mm["rv"] = mm.mv / np.maximum(mm.ml, 1)
    for app in APPS:
        a = (L.app == app) & (L.d >= "2026-10-20")
        base = L.loc[a, bk + ["team"]]
        o = mm[mm.app != app].groupby(bk).mv.mean().rename("o").reset_index()
        L.loc[a, "oth"] = -s[a.values] * base.merge(o, on=bk, how="left").o.values
    for app in ("prizepicks", "underdog", "sleeper"):
        a = L.app == app
        t = tow_by_app[app].copy(); t["rv"] = t.mv / np.maximum(t.ml, 1)
        base = L.loc[a, bk + ["team"]].reset_index(drop=True)
        pl = t.groupby(["d", "nk"]).rv.agg(["sum", "count"]).reset_index()
        x = base.merge(pl, on=["d", "nk"], how="left").merge(t[bk + ["rv"]], on=bk, how="left")
        L.loc[a, "pl_tow"] = -s[a.values] * ((x["sum"] - x.rv.fillna(0)) / (x["count"] - x.rv.notna()).replace(0, np.nan)).values
        team = L.loc[a, ["d", "nk", "team"]].drop_duplicates(["d", "nk"])
        tm = t.merge(team, on=["d", "nk"])
        tg = tm.groupby(["d", "team"]).rv.agg(["sum", "count"]).reset_index()
        own = tm.groupby(["d", "nk"]).rv.agg(["sum", "count"]).reset_index().rename(columns={"sum": "s0", "count": "c0"})
        x = base.merge(tg, on=["d", "team"], how="left").merge(own, on=["d", "nk"], how="left")
        L.loc[a, "tm_tow"] = -s[a.values] * ((x["sum"] - x.s0.fillna(0)) / (x["count"] - x.c0.fillna(0)).replace(0, np.nan)).values
    # Fliff sportsbook morning -> window (the only sportsbook with a morning capture)
    fm = mor[mor.app == "fliff"][bk + ["line", "O", "U"]].rename(columns={"line": "ml", "O": "mO", "U": "mU"})
    fw = win[win.app == "fliff"][bk + ["line", "O", "U"]].rename(columns={"line": "wl", "O": "wO", "U": "wU"})
    f = fw.merge(fm, on=bk)
    L = attach_intraday(L, H)
    a = L.d >= "2026-10-20"
    s = np.where(L.side == "U", 1.0, -1.0)
    x = L.loc[a, bk + ["side"]].merge(f, on=bk, how="left")
    sa = s[a.values]
    L.loc[a, "sb_tow"] = -sa * (x.wl - x.ml).values
    same = (x.wl == x.ml).values
    L.loc[a, "sb_q"] = np.where(same, prob(x.wO.values, x.wU.values, x.side.values) - prob(x.mO.values, x.mU.values, x.side.values),
                                np.where(x.wl.notna() & x.ml.notna(), np.sign(-sa * (x.wl - x.ml).values) * .05, np.nan))
    return L


def attach_history(L):
    g = L.sort_values("d").groupby(["app", "nk", "prop", "d"], as_index=False).line.median().sort_values(["app", "nk", "prop", "d"])
    k = g.groupby(["app", "nk", "prop"])
    g["p1"] = k.line.shift(1); g["p2"] = k.line.shift(2); g["pd"] = k.d.shift(1)
    g["m5"] = k.line.transform(lambda v: v.shift(1).rolling(5, min_periods=3).mean())
    gap = (pd.to_datetime(g.d) - pd.to_datetime(g.pd)).dt.days
    g.loc[gap > 14, ["p1", "p2", "m5"]] = np.nan
    L = L.merge(g[["app", "nk", "prop", "d", "p1", "p2", "m5"]], on=["app", "nk", "prop", "d"], how="left")
    s = np.where(L.side == "U", 1.0, -1.0)
    L["h1"] = -s * (L.line - L.p1); L["h2"] = -s * (L.p1 - L.p2); L["h5"] = -s * (L.line - L.m5)
    L["r5"] = L.h5 / np.maximum(L.m5, 1)
    return L


def gid(x):
    return str(x).replace("nba_", "").split(".")[0].lstrip("0") if x is not None else ""


def attach_news(L):
    T, M, G = [], [], []
    for a, b in months("2024-10-01"):
        if a[5:7] in ("07", "08", "09"):
            continue
        T.append(q(f"SELECT game_date::text d, team, cut, vac_min::float8 v, vac_usg::float8 u, vac_ast::float8 va, vac_reb::float8 vr, n_quest::float8 nq, fresh25::float8 fr FROM {S}x2_avail_team WHERE game_date BETWEEN %s AND %s", (a, b)))
        M.append(q(f"SELECT game_date::text d, player_id pid, cut::int cut, e_min::float8 e, p_play::float8 pp FROM {S}x2_avail_minutes WHERE game_date BETWEEN %s AND %s AND cut IN (0,2)", (a, b)))
    T = pd.concat(T, ignore_index=True); M = pd.concat(M, ignore_index=True)
    G = q(f"SELECT game_date::text d, game_id, spread_move::float8 sm, total_move::float8 tmv FROM {S}x2_signals_game")
    at = T[T.cut == "atline"].drop(columns="cut").drop_duplicates(["d", "team"])
    mo = T[T.cut == "morning"][["d", "team", "v"]].rename(columns={"v": "v0"}).drop_duplicates(["d", "team"])
    at = at.merge(mo, on=["d", "team"], how="left"); at["dv"] = at.v - at.v0
    L = L.merge(at, on=["d", "team"], how="left")
    L = L.merge(at[["d", "team", "v", "dv", "nq"]].rename(columns={"team": "opp", "v": "ov", "dv": "odv", "nq": "onq"}), on=["d", "opp"], how="left")
    m2 = M[M.cut == 2].drop_duplicates(["d", "pid"])[["d", "pid", "e", "pp"]]
    m0 = M[M.cut == 0].drop_duplicates(["d", "pid"])[["d", "pid", "e"]].rename(columns={"e": "e0"})
    mm = m2.merge(m0, on=["d", "pid"], how="left")
    L["pid"] = L.pid.astype("float"); mm["pid"] = mm.pid.astype("float")
    L = L.merge(mm, on=["d", "pid"], how="left")
    L["de"] = L.e - L.e0; L["ej"] = L.e - L.min10
    G["gk"] = G.game_id.map(gid); L["gk"] = L.game_id.map(gid)
    L = L.merge(G.drop(columns="game_id").drop_duplicates(["d", "gk"]), on=["d", "gk"], how="left")
    hm = np.where(L.is_home.fillna(False).astype(bool), -1.0, 1.0)
    L["fav"] = hm * L.sm
    pr = L["prop"]
    mt = np.select([pr == "assists", pr == "rebounds", pr.isin(["points", "pra", "pts_ast", "pts_reb", "threes_made"]), pr == "reb_ast"],
                   [L.va, L.vr, L.u, (L.va + L.vr) / 2], np.nan)
    L["mt"] = mt
    emit("meta", vac_cov=float(L.v.notna().mean()), emin_cov=float(L.e.notna().mean()), q_mt=S7.clean(list(np.nanquantile(mt, [.5, .75, .9]))),
         q_u=S7.clean(list(np.nanquantile(L.u, [.5, .75, .9]))))
    return L


# ------------------------------------------------------------------ intraday history (every pull we hold, 2026-27)
PPS = {"Points": "points", "Rebounds": "rebounds", "Assists": "assists", "3-PT Made": "threes_made", "Pts+Rebs+Asts": "pra",
       "Pts+Rebs": "pts_reb", "Pts+Asts": "pts_ast", "Rebs+Asts": "reb_ast", "Blocked Shots": "blocks", "Steals": "steals",
       "Blks+Stls": "stocks", "Turnovers": "turnovers"}


def load_pp_pulls():
    out = []
    for m in ("202609", "202610", "202611", "202612"):
        d = q("""SELECT left(start_time,10) d, player, stat, line::float8 line, run_file FROM nba_market.pp_board_row
                 WHERE league=7 AND odds='standard' AND run_file LIKE %s AND stat = ANY(%s)""", (f"pp_payout_map_{m}%", list(PPS)))
        if len(d):
            out.append(d)
    d = pd.concat(out, ignore_index=True)
    d["prop"] = d.stat.map(PPS)
    d["fetched_at"] = pd.to_datetime(d.run_file.str.extract(r"(\d{8}T\d{6})")[0], format="%Y%m%dT%H%M%S", utc=True)
    d["app"] = "prizepicks"
    return d


def load_ud_pulls():
    out = []
    for a, b in months("2026-10-20"):
        d = q("""SELECT game_date::text d, player, market_key mk, line::float8 line, fetched_at FROM nba_market.ud_line_flags
                 WHERE game_date BETWEEN %s AND %s AND is_alt IS NOT TRUE AND market_key = ANY(%s) AND line IS NOT NULL""", (a, b, list(MK)))
        if len(d):
            out.append(d)
    d = pd.concat(out, ignore_index=True)
    d["prop"] = d.mk.map(MK); d["app"] = "underdog"
    return d


def attach_intraday(L, H):
    nk_all = set(L.nk)
    extra = []
    for src in (load_pp_pulls(), load_ud_pulls()):
        nm = {p: (norm(p), norm2(p)) for p in src.player.unique()}
        src["nk1"] = src.player.map(lambda p: nm[p][0]); src["nk2"] = src.player.map(lambda p: nm[p][1])
        src["lab"] = "intra"
        extra.append(src[["d", "app", "nk1", "nk2", "prop", "line", "fetched_at", "lab"]])
    A = pd.concat([H] + extra, ignore_index=True)
    A = A[A.app.isin(["prizepicks", "underdog", "sleeper"])].copy()
    A["nk"] = np.where(A.nk1.isin(nk_all), A.nk1, A.nk2)
    A["t"] = pd.to_datetime(A.fetched_at, utc=True)
    cut = A[A.lab == "window"].groupby(["app", "d"]).t.max().rename("cut").reset_index()
    cut["cut"] = cut.cut + pd.Timedelta(minutes=10)
    A = A.merge(cut, on=["app", "d"])
    A = A[A.t <= A.cut]
    emit("meta", intraday_rows={a: int((A.app == a).sum()) for a in A.app.unique()},
         pulls_per_day={a: float(g.groupby("d").t.nunique().median()) for a, g in A.groupby("app")})
    G = ["app", "d", "nk", "prop"]
    A = A.groupby(G + ["t", "cut"], as_index=False).agg(line=("line", "median"))
    A = A.sort_values(G + ["t"]).reset_index(drop=True)
    g = A.groupby(G, sort=False)
    dl = g.line.diff().fillna(0)
    A["chg"] = (dl != 0).astype(int); A["sg"] = np.sign(dl); A["up"] = (dl > 0).astype(int); A["dn"] = (dl < 0).astype(int)
    A["tchg"] = A.t.where(A.chg == 1)
    A["old3"] = A.line.where(A.t <= A.cut - pd.Timedelta(hours=3))
    g = A.groupby(G, sort=False)
    R = g.agg(open=("line", "first"), last=("line", "last"), n=("chg", "sum"), net=("sg", "sum"), up=("up", "sum"), dn=("dn", "sum"),
              t0=("t", "first"), tc=("tchg", "max"), old3=("old3", "last"), cut=("cut", "first"), obs=("t", "size")).reset_index()
    R["age"] = (R.cut - R.t0).dt.total_seconds() / 3600
    R["since"] = (R.cut - R.tc).dt.total_seconds() / 3600
    R["rec"] = R["last"] - R.old3
    # reposted: missing from at least one intraday pull between first sight and build (PrizePicks / Underdog pull tables only)
    rp = []
    for app, src in zip(("prizepicks", "underdog"), extra):
        src = src.copy(); src["nk"] = np.where(src.nk1.isin(nk_all), src.nk1, src.nk2); src["t"] = pd.to_datetime(src.fetched_at, utc=True)
        src = src.merge(cut[cut.app == app][["d", "cut"]], on="d"); src = src[src.t <= src.cut]
        src["k"] = src.groupby("d").t.rank(method="dense")
        last = src.groupby("d").k.max()
        x = src.groupby(["d", "nk", "prop"]).k.agg(["min", "nunique"]).reset_index()
        x["gapn"] = x.d.map(last).astype(float) - x["min"] + 1 - x["nunique"]
        x["app"] = app; rp.append(x[["app", "d", "nk", "prop", "gapn"]])
    R = R.merge(pd.concat(rp), on=G, how="left")
    L = L.merge(R[G + ["open", "n", "net", "up", "dn", "age", "since", "rec", "gapn", "obs"]], on=G, how="left")
    s = np.where(L.side == "U", 1.0, -1.0)
    L["i_mv"] = -s * (L.line - L.open); L["i_net"] = -s * L.net; L["i_rec"] = -s * L.rec
    L["i_rel"] = L.i_mv / np.maximum(L.line, 1)
    # PrizePicks / Underdog intraday move applied to every app's leg on the same player and prop
    for src, c in (("prizepicks", "x_pp"), ("underdog", "x_ud")):
        r = R[R.app == src][["d", "nk", "prop", "open", "last"]].copy()
        r["mv"] = r["last"] - r.open
        x = L[["d", "nk", "prop"]].merge(r[["d", "nk", "prop", "mv"]], on=["d", "nk", "prop"], how="left")
        L[c] = np.where(L.app == src, np.nan, -s * x.mv.values)
    # first post versus build time, every leg (no selection): same leg settled at the first line seen
    sa = L.stat_actual.values.astype(float)
    op = L.open.values.astype(float)
    won = np.where(sa == op, np.nan, np.where((sa < op) == (L.side.values == "U"), 1.0, 0.0))
    be = np.select([L.app == "prizepicks", L.app == "betr", L.app == "underdog"], [.5503, .5425, .5345 / L.mult.fillna(1)], 1 / L.mult)
    pr_o = np.where(np.isfinite(won), np.where(won == 1, 1 / be - 1, -1.0), np.nan)
    pr_w = np.where(L.st == "W", 1 / be - 1, np.where(L.st == "L", -1.0, np.nan))
    for app in ("prizepicks", "underdog", "sleeper"):
        for side in ("U", "O"):
            for sub in ("all", "moved"):
                for w, x0, x1 in (("h1", "2026-10-01", "2026-11-24"), ("h2", "2026-11-25", "2027-06-30")):
                    k = ((L.app == app) & (L.side == side) & (L.d >= x0) & (L.d <= x1)).values & np.isfinite(pr_o) & np.isfinite(pr_w) & np.isfinite(sa)
                    if sub == "moved":
                        k &= (L.line.values != op)
                    if k.sum() < 100:
                        continue
                    days, inv = np.unique(L.d.values[k].astype(str), return_inverse=True)
                    n = np.bincount(inv).astype(float)
                    emit("firstpost", app=app, side=side, sub=sub, win=w, n=int(k.sum()), first=boot(n, np.bincount(inv, pr_o[k])),
                         build=boot(n, np.bincount(inv, pr_w[k])), diff=boot(n, np.bincount(inv, pr_o[k] - pr_w[k])))
    emit("meta", intraday_cov={a: float(L.open[(L.app == a) & (L.d >= "2026-10-20")].notna().mean()) for a in APPS})
    return L


# ------------------------------------------------------------------ conditions
def conditions(L):
    C = {}

    def add(name, fam, v):
        C[name] = (fam, np.asarray(v, dtype=bool))
    x = {c: L[c].values.astype(float) for c in ("mv_tow", "mv_rel", "dq", "newl", "newp", "pl_tow", "tm_tow", "oth", "sb_q", "sb_tow", "h1", "h2",
                                              "h5", "r5", "v", "dv", "ov", "odv", "nq", "onq", "fr", "u", "mt", "e", "pp", "de", "ej", "sm", "tmv", "fav")}
    mv, dq, oth, sq, h1, h2, h5 = (x[k] for k in ("mv_tow", "dq", "oth", "sb_q", "h1", "h2", "h5"))
    U = L.side.values == "U"
    with np.errstate(invalid="ignore"):
        # own app line / price, first capture -> build (2026-27)
        add("line_toward", "own_move", mv > 0); add("line_toward1", "own_move", mv >= 1); add("line_against", "own_move", mv < 0)
        add("line_against1", "own_move", mv <= -1); add("line_same", "own_move", mv == 0); add("line_toward5pct", "own_move", x["mv_rel"] >= .05)
        add("line_against5pct", "own_move", x["mv_rel"] <= -.05); add("line_new_since_morning", "age", x["newl"] == 1)
        add("player_new_since_morning", "age", x["newp"] == 1)
        add("price_toward1", "own_price", dq >= .01); add("price_toward3", "own_price", dq >= .03); add("price_against1", "own_price", dq <= -.01)
        add("price_against3", "own_price", dq <= -.03); add("price_still", "own_price", np.abs(dq) < .002)
        add("any_toward", "own_move", (mv > 0) | (dq >= .02)); add("any_against", "own_move", (mv < 0) | (dq <= -.02))
        add("old_and_still", "age", (mv == 0) & ((np.abs(dq) < .002) | np.isnan(dq)))
        add("player_other_toward", "player_move", x["pl_tow"] > .01); add("player_other_against", "player_move", x["pl_tow"] < -.01)
        add("team_other_toward", "team_move", x["tm_tow"] > .015); add("team_other_against", "team_move", x["tm_tow"] < -.015)
        add("otherapps_toward", "cross_app", oth > 0); add("otherapps_toward5", "cross_app", oth >= .5); add("otherapps_against", "cross_app", oth < 0)
        add("otherapps_against5", "cross_app", oth <= -.5); add("stale_vs_apps_toward", "cross_app", (oth > 0) & (mv == 0))
        add("stale_vs_apps_against", "cross_app", (oth < 0) & (mv == 0)); add("confirmed_by_apps", "cross_app", (mv > 0) & (oth > 0))
        add("book_toward", "book_move", sq >= .01); add("book_toward3", "book_move", sq >= .03); add("book_against", "book_move", sq <= -.01)
        add("book_against3", "book_move", sq <= -.03); add("book_line_toward", "book_move", x["sb_tow"] > 0)
        add("book_line_against", "book_move", x["sb_tow"] < 0); add("stale_vs_book_toward", "book_move", (sq >= .02) & ((mv == 0) | np.isnan(mv)) & ((np.abs(dq) < .01) | np.isnan(dq)))
        add("stale_vs_book_against", "book_move", (sq <= -.02) & ((mv == 0) | np.isnan(mv)) & ((np.abs(dq) < .01) | np.isnan(dq)))
        # intraday: first pull seen -> build (every pull held)
        iv, inet, irec, n_, age, since, gapn = (L[c].values.astype(float) for c in ("i_mv", "i_net", "i_rec", "n", "age", "since", "gapn"))
        add("i_toward", "intraday", iv > 0); add("i_toward1", "intraday", iv >= 1); add("i_against", "intraday", iv < 0)
        add("i_against1", "intraday", iv <= -1); add("i_same", "intraday", iv == 0); add("i_moves0", "intraday", n_ == 0)
        add("i_moves1", "intraday", n_ == 1); add("i_moves2plus", "intraday", n_ >= 2); add("i_steam_toward", "intraday", inet >= 2)
        add("i_steam_against", "intraday", inet <= -2); add("i_reversal", "intraday", (L.up.values > 0) & (L.dn.values > 0))
        add("i_recent3h_toward", "intraday", irec > 0); add("i_recent3h_against", "intraday", irec < 0)
        add("i_age_lt3h", "intraday", age < 3); add("i_age_3to8h", "intraday", (age >= 3) & (age < 8)); add("i_age_gt8h", "intraday", age >= 8)
        add("i_age_gt20h", "intraday", age >= 20); add("i_changed_last2h", "intraday", since < 2); add("i_stable6h_after_move", "intraday", since >= 6)
        add("i_reposted", "intraday", gapn >= 1); add("i_never_pulled", "intraday", gapn == 0)
        for c, nm in (("x_pp", "pp"), ("x_ud", "ud")):
            y = L[c].values.astype(float)
            add(f"{nm}_intra_toward", "intraday", y > 0); add(f"{nm}_intra_against", "intraday", y < 0)
            add(f"{nm}_intra_toward_app_still", "intraday", (y > 0) & (iv == 0)); add(f"{nm}_intra_against_app_still", "intraday", (y < 0) & (iv == 0))
        # line history (all seasons)
        for t in (.5, 1, 2):
            add(f"hist_up_hard{t}", "line_hist", h1 >= t); add(f"hist_eased{t}", "line_hist", h1 <= -t)
        add("hist_same", "line_hist", h1 == 0); add("hist_none", "line_hist", np.isnan(h1))
        for t in (.75, 1.5, 3):
            add(f"l5_hard{t}", "line_hist", h5 >= t); add(f"l5_easy{t}", "line_hist", h5 <= -t)
        add("l5_flat", "line_hist", np.abs(h5) < .5); add("l5_hard10pct", "line_hist", x["r5"] >= .1); add("l5_easy10pct", "line_hist", x["r5"] <= -.1)
        add("streak_hard", "line_hist", (h1 > 0) & (h2 > 0)); add("streak_easy", "line_hist", (h1 < 0) & (h2 < 0))
        add("reversal_to_easy", "line_hist", (h1 < 0) & (h2 > 0)); add("reversal_to_hard", "line_hist", (h1 > 0) & (h2 < 0))
        # news
        v, dv, ov, e, de, ej, mt = x["v"], x["dv"], x["ov"], x["e"], x["de"], x["ej"], x["mt"]
        add("vac0", "news_level", v == 0); add("vac25", "news_level", v >= 25); add("vac45", "news_level", v >= 45); add("vac70", "news_level", v >= 70)
        add("usg20", "usage", x["u"] >= .2); add("usg35", "usage", x["u"] >= .35)
        add("matched_share20", "usage", mt >= .2); add("matched_share35", "usage", mt >= .35); add("matched_share5", "usage", mt < .05)
        for pos_p, nm in ((["assists"], "ast"), (["rebounds"], "reb"), (["points"], "pts"), (["pra", "pts_reb", "pts_ast", "reb_ast"], "combo")):
            isp = L["prop"].isin(pos_p).values
            add(f"usage_{nm}_high", "usage", isp & (mt >= .25)); add(f"usage_{nm}_none", "usage", isp & (mt < .03))
        add("news_out_since_am10", "news_delta", dv >= 10); add("news_out_since_am25", "news_delta", dv >= 25)
        add("news_back_since_am10", "news_delta", dv <= -10); add("fresh_absence", "news_delta", x["fr"] > 0)
        add("own_min_up_since_am", "news_delta", de >= 2); add("own_min_down_since_am", "news_delta", de <= -2)
        add("opp_vac25", "opp_news", ov >= 25); add("opp_vac45", "opp_news", ov >= 45); add("opp_vac0", "opp_news", ov == 0)
        add("opp_out_since_am10", "opp_news", x["odv"] >= 10); add("team_q2", "quest", x["nq"] >= 2); add("team_q0", "quest", x["nq"] == 0)
        add("opp_q2", "quest", x["onq"] >= 2); add("own_quest", "quest", x["pp"] < .9); add("own_sure", "quest", x["pp"] >= .97)
        add("min_proj_up3", "minutes", ej >= 3); add("min_proj_up6", "minutes", ej >= 6); add("min_proj_down3", "minutes", ej <= -3)
        add("min_proj_down6", "minutes", ej <= -6); add("min_proj_flat", "minutes", np.abs(ej) < 1.5)
        # line vs news (app reacted or not)
        add("news_up_line_not_raised", "news_lag", (ej >= 3) & ((h1 * np.where(U, -1, 1)) <= 0))
        add("news_down_line_not_cut", "news_lag", (ej <= -3) & ((h1 * np.where(U, -1, 1)) >= 0))
        add("vac25_line_not_raised", "news_lag", (v >= 25) & ((h1 * np.where(U, -1, 1)) <= 0))
        add("raise_without_news", "news_lag", ((h1 * np.where(U, -1, 1)) > 0) & (v < 10))
        add("raise_with_news", "news_lag", ((h1 * np.where(U, -1, 1)) > 0) & (v >= 25))
        add("cut_without_news", "news_lag", ((h1 * np.where(U, -1, 1)) < 0) & (v < 10))
        add("cut_with_returns", "news_lag", ((h1 * np.where(U, -1, 1)) < 0) & (dv <= -10))
        add("am_news_line_still", "news_lag", (dv >= 10) & (mv == 0)); add("am_return_line_still", "news_lag", (dv <= -10) & (mv == 0))
        # game environment, morning -> window (2024-26 only)
        add("total_up15", "game_env", x["tmv"] >= 1.5); add("total_down15", "game_env", x["tmv"] <= -1.5)
        add("spread_moved15", "game_env", np.abs(x["sm"]) >= 1.5); add("team_fav_more1", "game_env", x["fav"] >= 1)
        add("team_dog_more1", "game_env", x["fav"] <= -1)
    return C


# ------------------------------------------------------------------ evaluation
W3 = [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("t26", "2026-10-01", "2027-06-30")]
HALF = [("h1", "2026-10-01", "2026-11-24"), ("h2", "2026-11-25", "2027-06-30")]


class Pool:
    """one app x side x ranker: rows sorted by (day, player, -score); top-N per day after filtering, one leg per player."""

    def __init__(s, idx, L, score, N=10, cap=600):
        sc = np.asarray(score, dtype=float)[idx]
        ok = np.isfinite(sc)
        idx, sc = idx[ok], sc[ok]
        d = L.d.values[idx]
        s.days, day = np.unique(d, return_inverse=True)
        o = np.lexsort((idx, -sc, day))
        idx, day = idx[o], day[o]                      # day order by score
        keep = np.arange(len(day)) - np.searchsorted(day, np.arange(len(s.days)))[day] < cap   # top 600 rows a day
        idx, day = idx[keep], day[keep]
        s.rows, s.day = idx, day
        key = day.astype(np.int64) * 100000 + pd.factorize(L.nk.values[idx])[0]
        s.bypl = np.argsort(key, kind="stable")        # positions grouped by player-day, best first
        s.key = key[s.bypl]
        s.start = np.searchsorted(day, np.arange(len(s.days)))
        s.N = N

    def top(s, mask, N=None):
        """mask over s.rows -> boolean selection (same order)."""
        N = N or s.N
        cand = np.flatnonzero(mask[s.bypl])
        sel = np.zeros(len(s.rows), bool)
        if not len(cand):
            return sel
        k = s.key[cand]
        first = np.ones(len(k), bool); first[1:] = k[1:] != k[:-1]
        sel[s.bypl[cand[first]]] = True
        cs = np.cumsum(sel)
        off = np.concatenate([[0], cs])[s.start]
        return sel & (cs - off[s.day] <= N)


def windows_for(app, fam, L, idx):
    own26 = fam in ("own_move", "age", "own_price", "player_move", "team_move", "cross_app", "book_move", "intraday")
    if fam == "game_env":
        return W3[:2]
    if own26 or app in ("sleeper", "fliff"):
        return HALF
    if app == "betr":
        return W3
    return W3


def seas(d):
    return np.where(d < "2025-07-01", "24-25", np.where(d < "2026-07-01", "25-26", "26-27"))


def boot(day_n, day_p, B=2000):
    ok = day_n > 0
    n, p = day_n[ok], day_p[ok]
    if len(n) < 5:
        return None
    ix = np.random.default_rng(3).integers(0, len(n), (B, len(n)))
    bs = p[ix].sum(1) / n[ix].sum(1)
    return [float(p.sum() / n.sum()), float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]


def boot_diff(n1, p1, n0, p0, B=2000):
    ok = (n1 > 0) | (n0 > 0)
    n1, p1, n0, p0 = n1[ok], p1[ok], n0[ok], p0[ok]
    if len(n1) < 5:
        return None
    ix = np.random.default_rng(4).integers(0, len(n1), (B, len(n1)))
    bs = p1[ix].sum(1) / np.maximum(n1[ix].sum(1), 1) - p0[ix].sum(1) / np.maximum(n0[ix].sum(1), 1)
    return [float(p1.sum() / max(n1.sum(), 1) - p0.sum() / max(n0.sum(), 1)), float(np.quantile(bs, .025)), float(np.quantile(bs, .975))]


def main():
    L = load_legs()
    L = attach_moves(L)
    L = attach_history(L)
    L = attach_news(L)
    L = L.reset_index(drop=True)
    log("panel", len(L))
    C = conditions(L)
    names = list(C); FM = np.stack([C[k][1] for k in names])          # nf x n
    # break-even, profit, settled flag
    be = np.select([L.app == "prizepicks", L.app == "betr", L.app == "underdog"], [.5503, .5425, .5345 / L.mult.fillna(1)], 1 / L.mult)
    settled = L.st.isin(["W", "L"]).values.astype(float)
    pr = np.where(L.st == "W", 1 / be - 1, np.where(L.st == "L", -1.0, 0.0))
    pr = np.where(np.isfinite(pr), pr, 0.0); settled = np.where(np.isfinite(be), settled, 0.0)
    pw = L.pw.values.astype(float)
    mv, dq, sq, oth, h5 = (L[k].values.astype(float) for k in ("mv_tow", "dq", "sb_q", "oth", "h5"))
    nan = np.full(len(L), np.nan)
    mag = np.where(np.isfinite(L.mv_rel.values), L.mv_rel.values, 0) + np.where(np.isfinite(dq), dq, 0)
    mag = np.where(mag == 0, np.nan, mag)
    rankers = {"pw": pw, "val": pw / be, "mkt": np.where(np.isfinite(L.pm.values.astype(float)), L.pm.values.astype(float) / be, nan)}
    # movement-only rankers (standalone selectors, no model)
    solo = {"follow_move": mag, "fade_move": -mag, "book_follow": np.where(sq != 0, sq, nan), "book_fade": np.where(sq != 0, -sq, nan),
            "apps_follow": np.where(oth != 0, oth, nan), "apps_fade": np.where(oth != 0, -oth, nan),
            "hist_l5_hard": h5, "hist_l5_easy": -h5, "min_jump": L.ej.values * np.where(L.side == "U", -1, 1), "usage": L.mt.values * np.where(L.side == "U", -1, 1),
            "intra_follow": np.where(L.i_rel.values != 0, L.i_rel.values, nan), "intra_fade": np.where(L.i_rel.values != 0, -L.i_rel.values, nan)}
    dall = L.d.values.astype(str)
    cells, P = [], {}
    rng = np.random.default_rng(9)
    for app in APPS:
        for side in ("U", "O", "B"):
            idx = np.flatnonzero((L.app.values == app) & ((L.side.values == side) | (side == "B")))
            if len(idx) < 1000:
                continue
            for rk, score in {**rankers, **solo}.items():
                if rk == "val" and app in ("prizepicks", "betr"):
                    continue
                pool = Pool(idx, L, score)
                if len(pool.rows) < 500:
                    continue
                d = dall[pool.rows]; st = settled[pool.rows]; p = pr[pool.rows]
                base = pool.top(np.ones(len(pool.rows), bool))
                winsets = {w: (d >= a) & (d <= b) for w, a, b in W3 + HALF}

                def stats(sel):
                    return {w: (float(st[sel & m].sum()), float(p[sel & m].sum())) for w, m in winsets.items() if (base & m).any()}
                b = stats(base)
                for w, (n, pp) in b.items():
                    pass
                emit("plain", app=app, side=side, ranker=rk, **{w: [n, pp / n if n else None] for w, (n, pp) in b.items()})
                for w, m in winsets.items():
                    if w in ("dev", "val", "t26") and m.any():
                        r = boot(np.bincount(pool.day, st * (base & m), len(pool.days)), np.bincount(pool.day, p * (base & m), len(pool.days)))
                        if r and rk in solo:
                            emit("solo_ci", app=app, side=side, ranker=rk, win=w, roi=r, n=float(st[base & m].sum()))
                if rk in solo:
                    continue
                key = (app, side, rk)
                P[key] = (pool, winsets, b)
                for j, nm in enumerate(names):
                    fam = C[nm][0]
                    wins = [w for w, a, bb in windows_for(app, fam, L, idx) if w in b and b[w][0] >= 100]
                    if len(wins) < 2:
                        continue
                    f = FM[j][pool.rows]
                    share = f.mean()
                    if share < .003 or share > .997:
                        continue
                    for mode in ("keep", "drop"):
                        sel = pool.top(f if mode == "keep" else ~f)
                        r = stats(sel)
                        sel_wins = wins[:2]
                        if any(r.get(w, (0, 0))[0] < 80 for w in sel_wins):
                            continue
                        use = set(wins) | ({"t26", "h1", "h2"} if wins[0] == "h1" else {"t26"})
                        if wins[0] != "h1":
                            use -= {"h1", "h2"}
                        r = {w: v for w, v in r.items() if w in use and v[0] >= 30}
                        diff = {w: r[w][1] / r[w][0] - b[w][1] / b[w][0] for w in r if b[w][0]}
                        roi = {w: r[w][1] / r[w][0] for w in r}
                        cells.append(dict(app=app, side=side, ranker=rk, cond=nm, fam=fam, mode=mode, share=float(share), sel=sel_wins,
                                          s=min(diff[w] for w in sel_wins), n={w: r[w][0] for w in r}, roi=roi, diff=diff, j=j))
            log("grid", app, side, len(cells))
    emit("meta", cells=len(cells), conditions=len(names), legs=len(L))

    # ---------------- standalone condition selectors (no ranker): all legs with F, one per player-day-prop
    nsolo = 0
    for app in APPS:
        for side in ("U", "O"):
            a = (L.app.values == app) & (L.side.values == side)
            if not a.any():
                continue
            rand = {w: float(pr[a & (dall >= x) & (dall <= y)].sum() / max(settled[a & (dall >= x) & (dall <= y)].sum(), 1)) for w, x, y in W3 + HALF}
            emit("random", app=app, side=side, roi=rand)
            ia = np.flatnonzero(a)
            for j, nm in enumerate(names):
                fam = C[nm][0]
                ii = ia[FM[j][ia]]
                if len(ii) < 200:
                    continue
                wins = windows_for(app, fam, L, ii)
                r = {}
                for w, x, y in wins:
                    k = ii[(dall[ii] >= x) & (dall[ii] <= y)]
                    n = settled[k].sum()
                    if n >= 100:
                        r[w] = (float(n), float(pr[k].sum() / n))
                if len(r) < 2:
                    continue
                nsolo += 1
                if all(v[1] > 0 for v in r.values()):
                    ci = {}
                    for w, x, y in wins:
                        if w in r:
                            k = ii[(dall[ii] >= x) & (dall[ii] <= y)]
                            _, inv = np.unique(dall[k], return_inverse=True)
                            ci[w] = boot(np.bincount(inv, settled[k]), np.bincount(inv, pr[k]))
                    emit("standalone_pos", app=app, side=side, cond=nm, r=r, ci=ci, rand={w: rand[w] for w in r})
                emit("standalone", app=app, side=side, cond=nm, r=r)
    emit("meta", standalone_cells=nsolo)
    log("standalone", nsolo)

    # ---------------- shuffle null: permute the condition rows within app x day x side, recompute every grid cell
    global NULL
    grp = pd.factorize(L.app + "|" + L.d + "|" + L.side)[0]
    base_order = np.argsort(grp, kind="stable")
    bykey = {}
    for i, c in enumerate(cells):
        bykey.setdefault((c["app"], c["side"], c["ranker"]), []).append(i)
    NULL = dict(grp=grp, base_order=base_order, bykey=bykey, cells=cells, FM=FM, P=P, settled=settled, pr=pr, n=len(L))
    maxs = np.full(REPS, -9.0); maxroi = np.full(REPS, -9.0); npos = np.zeros(REPS)
    maxs_app = {a: np.full(REPS, -9.0) for a in APPS}
    obs = np.array([c["s"] for c in cells]); exc = np.zeros(len(cells))
    capp = np.array([c["app"] for c in cells])
    t = time.time(); done = 0
    limit = float(os.environ.get("MAXSEC", "14000"))
    with mp.get_context("fork").Pool(int(os.environ.get("PROCS", "4"))) as workers:
        for rep, (sv, mr) in enumerate(workers.imap(null_rep, range(REPS))):
            ok = np.isfinite(sv)
            if ok.any():
                maxs[rep] = sv[ok].max(); maxroi[rep] = mr[ok].max(); npos[rep] = (sv[ok] > 0).sum()
                for a in APPS:
                    k = ok & (capp == a)
                    if k.any():
                        maxs_app[a][rep] = sv[k].max()
                exc += np.where(ok, sv >= obs, False)
            done = rep + 1
            if rep % 10 == 0:
                log("null rep", rep, f"{(time.time()-t)/(rep+1):.1f}s/rep")
            if time.time() - T0 > limit:
                break
    exceed = {id(c): exc[i] for i, c in enumerate(cells)}
    maxs, maxroi, npos = maxs[:done], maxroi[:done], npos[:done]
    obs_npos = sum(c["s"] > 0 for c in cells)
    obs_minroi = max(min(c["roi"][w] for w in c["sel"]) for c in cells)
    emit("null", reps=done, obs_best_s=max(c["s"] for c in cells), null_best_s=[float(np.quantile(maxs, q_)) for q_ in (.5, .95)],
         p_best=float((maxs >= max(c["s"] for c in cells)).mean()), obs_best_minroi=obs_minroi,
         null_best_minroi=[float(np.quantile(maxroi, q_)) for q_ in (.5, .95)], p_minroi=float((maxroi >= obs_minroi).mean()),
         obs_npos=obs_npos, null_npos=[float(np.quantile(npos, q_)) for q_ in (.5, .95)], p_npos=float((npos >= obs_npos).mean()))
    for app in APPS:
        cs = [c for c in cells if c["app"] == app]
        if cs:
            best = max(c["s"] for c in cs)
            emit("null_app", app=app, cells=len(cs), obs=best, p95=float(np.quantile(maxs_app[app][:done], .95)), p=float((maxs_app[app][:done] >= best).mean()))
    for c in cells:
        c["p1"] = exceed[id(c)] / max(done, 1)
        c["fw"] = float((maxs_app[c["app"]][:done] >= c["s"]).mean()) if done else None
    for c in cells:
        emit("cell", **{k: v for k, v in c.items() if k != "j"})
    # family summary across apps: mean gain per condition and mode
    fs = {}
    for c in cells:
        if c["ranker"] == "pw" and c["side"] in ("U", "O"):
            fs.setdefault((c["fam"], c["cond"], c["mode"], c["side"]), []).append(c)
    for (fam, cond, mode, side), cs in fs.items():
        wn = sorted({w for c in cs for w in c["diff"]})
        emit("across", fam=fam, cond=cond, mode=mode, side=side, apps=len(cs), diff={w: float(np.mean([c["diff"][w] for c in cs if w in c["diff"]])) for w in wn})

    # ---------------- candidates: positive gain in every window AND positive ROI in every window
    cand = [c for c in cells if all(v > 0 for v in c["diff"].values()) and all(v > 0 for v in c["roi"].values()) and len(c["roi"]) >= 2]
    emit("meta", candidates=len(cand))
    pick = []
    for app in APPS:
        for side in ("U", "O", "B"):
            cs = sorted([c for c in cand if c["app"] == app and c["side"] == side], key=lambda c: -min(c["diff"].values()))
            seen = set()
            for c in cs:
                if c["cond"] in seen:
                    continue
                seen.add(c["cond"]); pick.append(c)
                if len(seen) >= 3:
                    break
    for c in pick:
        pool, winsets, b = P[(c["app"], c["side"], c["ranker"])]
        st = settled[pool.rows]; p = pr[pool.rows]; f = FM[c["j"]][pool.rows]
        det = {}
        for N in (5, 10, 20):
            sel = pool.top(f if c["mode"] == "keep" else ~f, N); base = pool.top(np.ones(len(f), bool), N)
            for w, m in winsets.items():
                if w not in c["roi"] and w != "t26":
                    continue
                if not (sel & m).any():
                    continue
                a1 = [np.bincount(pool.day, v * (sel & m), len(pool.days)) for v in (st, p)]
                a0 = [np.bincount(pool.day, v * (base & m), len(pool.days)) for v in (st, p)]
                det[f"{N}|{w}"] = dict(roi=boot(*a1), diff=boot_diff(a1[0], a1[1], a0[0], a0[1]), n=float(st[sel & m].sum()))
        emit("detail", app=c["app"], side=c["side"], ranker=c["ranker"], cond=c["cond"], mode=c["mode"], fw=c["fw"], det=det)
    log("details", len(pick))
    slips(L, FM, P, pick)

    store = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)     # the load connection has been idle for hours
    with store.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {S}x2_move9_out")
        cur.execute(f"CREATE TABLE {S}x2_move9_out (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {S}x2_move9_out (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
    log("DONE", len(OUT))


NULL = None


def null_rep(rep):
    """one shuffle: condition rows permuted within app x day x side; -> (gain on the choosing windows, min ROI) per grid cell."""
    N = NULL
    rng = np.random.default_rng(1000 + rep)
    order = np.lexsort((rng.random(N["n"]), N["grp"]))
    perm = np.empty(N["n"], np.int64); perm[N["base_order"]] = order
    sv = np.full(len(N["cells"]), np.nan); mr = np.full(len(N["cells"]), np.nan)
    for key, ids in N["bykey"].items():
        pool, winsets, b = N["P"][key]
        st = N["settled"][pool.rows]; p = N["pr"][pool.rows]; src = perm[pool.rows]
        for i in ids:
            c = N["cells"][i]
            f = N["FM"][c["j"]][src]
            sel = pool.top(f if c["mode"] == "keep" else ~f)
            vals, rois = [], []
            for w in c["sel"]:
                k = sel & winsets[w]
                n = st[k].sum()
                if n < 40:
                    vals = None; break
                roi = p[k].sum() / n
                rois.append(roi); vals.append(roi - b[w][1] / b[w][0])
            if vals is not None:
                sv[i] = min(vals); mr[i] = min(rois)
    return sv, mr


STRUCT = {"prizepicks": [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)],
          "underdog": [("standard", 2)] + [("flex", k) for k in range(3, 7)],
          "sleeper": [("max", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)],
          "fliff": [("max", k) for k in range(2, 7)],
          "betr": [("perfect", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)]}


def slips(L, FM, P, pick):
    """all structures for the best two picks per app and their plain ranker."""
    slate = L.groupby("d").gk.nunique().to_dict()
    top = []
    for app in APPS:
        cs = sorted([c for c in pick if c["app"] == app], key=lambda c: (c["fw"], -min(c["roi"].values())))[:2]
        top += cs
    cols = L[["app", "nk", "prop", "line", "side", "mult", "team", "gk", "st", "d"]].values
    done_plain = set()
    for c in top:
        pool, winsets, b = P[(c["app"], c["side"], c["ranker"])]
        f = FM[c["j"]][pool.rows]
        variants = [(f"{c['mode']} {c['cond']}", pool.top(f if c["mode"] == "keep" else ~f))]
        pk = (c["app"], c["side"], c["ranker"])
        if pk not in done_plain:
            done_plain.add(pk); variants.append(("plain", pool.top(np.ones(len(f), bool))))
        for label, sel in variants:
            days = {}
            for i in pool.rows[sel]:
                app, nk, prop, line, side, mult, team, gk, st, d = cols[i]
                m = float(mult) if mult == mult and mult is not None else 1.0
                days.setdefault(d, []).append(S7.Leg(app, d, nk, prop, line, side, m, team, gk, st))
            ad = sorted(days)
            dd = np.array(ad); onegame = np.array([slate.get(x, 0) <= 1 for x in ad])
            for stru, k in STRUCT[c["app"]]:
                sd = S7.SetDef("x", 10, k, stru, c["app"])
                try:
                    _, Z, _, _ = S7.run([("x", sd)], {"x": days}, slate, 10, ad)
                except Exception as ex:
                    emit("slip_err", app=c["app"], stru=stru, k=k, err=str(ex)[:200]); continue
                for era in (("today", "paid") if (c["app"] == "underdog" and k == 2) else ("today",)):
                    z = Z[era]
                    S_, N_, Cn, Wn = (z[x].sum(0) for x in "SNCW")
                    for per, a, bb in S7.PER:
                        m = (dd >= a) & (dd <= bb)
                        if m.any() and (S_[:, m] > 0).any():
                            r = S7.summarize(dd[m], onegame[m], S_[:, m], N_[:, m], Cn[:, m], Wn[:, m])
                            if r:
                                emit("slip", app=c["app"], side=c["side"], ranker=c["ranker"], variant=label, stru=stru, k=k, era=era, per=per, **r)
            log("slips", c["app"], c["side"], c["ranker"], label)


# ------------------------------------------------------------------ run fixes (run 1 hit the statement limit on the 3-table join)
def q(sql, args=None):
    for i in range(4):
        try:
            with conn.cursor() as cur:
                cur.execute(sql, args)
                d = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
            for c in d.columns.intersection(["line", "mult", "price", "pid", "pm", "min10", "stat_actual", "pw", "v", "u", "va", "vr", "nq", "fr",
                                             "e", "pp", "sm", "tmv", "nk_id", "prop_id"]):
                d[c] = pd.to_numeric(d[c], errors="coerce").astype(float)     # empty or all-null pulls came back as objects
            return d
        except psycopg.errors.QueryCanceled:
            log("statement limit, retry", i)
            time.sleep(120)
    raise RuntimeError("query kept hitting the statement limit")


def load_legs():
    """three plain index reads per app and month, joined here instead of in the database."""
    conn.execute("SET statement_timeout = '1800s'")
    names = q(f"SELECT nk_id, name_key nk FROM {S}x2_final2_names"); props = q(f"SELECT prop_id, prop FROM {S}x2_final2_props")
    K = ["d", "nk", "prop", "line", "side"]
    out = []
    for app, code in APPS.items():
        start = "2024-10-01" if app in ("prizepicks", "underdog") else "2025-10-01" if app == "betr" else "2026-10-01"
        types = ["regular", "lower_payout", "higher_payout"] if app == "underdog" else ["regular"]
        special = [0, 3] if app == "prizepicks" else [0]
        for a, b in months(start):
            if a[5:7] in ("07", "08", "09"):
                continue
            d = q(f"""SELECT game_date::text d, name_key nk, prop, line::float8 line, side::text side, mult::float8 mult, team, opp, game_id,
              player_id pid, is_home, p_mkt::float8 pm, min10::float8 min10, stat_actual::float8 stat_actual FROM {S}x2_legs
              WHERE app=%s AND game_date BETWEEN %s AND %s AND is_alt IS NOT TRUE AND line_type = ANY(%s) AND line>0 AND coalesce(defect,0)=0
                AND prediction_market IS NOT TRUE AND coalesce(side_status,1)=1 AND coalesce(special,0) = ANY(%s) AND playable IS NOT FALSE""",
                  (app, a, b, types, special))
            if not len(d):
                continue
            st = q(f"""SELECT game_date::text d, name_key nk, prop, line::float8 line, side::text side, status::text st FROM {S}x2_settle_legs
                       WHERE app=%s AND game_date BETWEEN %s AND %s""", (app, a, b))
            d = d.merge(st.drop_duplicates(K), on=K)
            sc = q(f"""SELECT game_date::text d, nk_id, prop_id, line::float8 line, side::text side, p_win::float8 pw FROM {S}x2_final2_scores
                       WHERE app=%s AND game_date BETWEEN %s AND %s""", (code, a, b))
            if len(sc):
                sc = sc.merge(names, on="nk_id").merge(props, on="prop_id")
                d = d.merge(sc[K + ["pw"]].drop_duplicates(K), on=K, how="left")
            else:
                d["pw"] = np.nan
            d["app"] = app; out.append(d)
        log("legs", app, sum(len(x) for x in out if x.app.iat[0] == app))
    L = pd.concat(out, ignore_index=True).drop_duplicates(["app"] + K)
    L = L[L.st.isin(["W", "L", "V", "T"])].copy()
    dq = []
    for a, b in months("2024-10-01"):
        if a[5:7] in ("07", "08", "09"):
            continue
        w = S7.QUERIES["disc"][0].replace("app NOT IN ('prizepicks','pick6')", "app = ANY(ARRAY['underdog','sleeper','betr','fliff','fliff_sb'])")
        w = w.replace("WHERE app", f"WHERE game_date BETWEEN '{a}' AND '{b}' AND app")
        dq.append(q(w + " SELECT game_date::text d, name_key nk, prop, line::float8 line FROM t"))
    disc = pd.concat(dq, ignore_index=True)
    log("discounted keys", len(disc))
    disc["x"] = 1; disc["app"] = "prizepicks"
    L = L.merge(disc.drop_duplicates(["app", "d", "nk", "prop", "line"]), on=["app", "d", "nk", "prop", "line"], how="left")
    L = L[L.x.isna()].drop(columns="x")
    L = L[~((L.app == "prizepicks") & ((L.line % 1) == 0))].reset_index(drop=True)
    return L


def load_pp_pulls():
    d = q("""SELECT left(start_time,10) d, player, stat, line::float8 line, run_file FROM nba_market.pp_board_row
             WHERE league=7 AND odds='standard' AND stat = ANY(%s)""", (list(PPS),))
    d["prop"] = d.stat.map(PPS)
    d["fetched_at"] = pd.to_datetime(d.run_file.str.extract(r"(\d{8}T\d{6})")[0], format="%Y%m%dT%H%M%S", utc=True)
    d["app"] = "prizepicks"
    log("prizepicks pulls", len(d))
    return d


FLUSHED = [0]


def flush():
    """append what is new to the output table, so a later failure keeps the finished stages."""
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c, c.cursor() as cur:
        if not FLUSHED[0]:
            cur.execute(f"DROP TABLE IF EXISTS {S}x2_move9_out")
            cur.execute(f"CREATE TABLE {S}x2_move9_out (id serial, section text, data jsonb)")
        rows = OUT[FLUSHED[0]:]
        with cur.copy(f"COPY {S}x2_move9_out (section, data) FROM STDIN") as cp:
            for r in rows:
                cp.write_row(r)
        FLUSHED[0] += len(rows)


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
    if a and a[0] == "standalone":
        for i, c in enumerate(sys._getframe(1).f_locals["cells"]):     # observed cells saved before the shuffle null starts
            emit("cell0", i=i, **{k: v for k, v in c.items() if k != "j"})
        os.environ["MAXSEC"] = str(int(min(time.time() - T0 + 7500, 16500)))
    if a and a[0] in ("panel", "standalone", "details", "slips") and len(OUT) > FLUSHED[0]:
        flush()


# ------------------------------------------------------------------ the elected sets (ELECTED=1): every condition on their own ranked pools
EW = [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("t26", "2026-10-01", "2027-06-30"),
      ("h1", "2026-10-01", "2026-11-24"), ("h2", "2026-11-25", "2027-06-30"), ("26a", "2026-10-01", "2026-11-08"), ("26b", "2026-11-09", "2027-06-30")]


def main_elected():
    """keep / drop / first (tie-break to the front) of each condition on the pool of each elected set, settled as its own slips."""
    globals()["flush"] = lambda: None                                   # leaves x2_move9_out as it is
    pools, slate, _ = S7.load()
    OUT.clear(); S7.OUT.clear()
    L = load_legs(); L = attach_moves(L); L = attach_history(L); L = attach_news(L); L = L.reset_index(drop=True)
    C = conditions(L); names = list(C); FM = np.stack([C[k][1] for k in names])
    at = {(a, d, nk, prop, round(float(ln), 2), s): i for i, (a, d, nk, prop, ln, s) in enumerate(L[["app", "d", "nk", "prop", "line", "side"]].values)}
    log("elected panel", len(L))

    def settle_set(sd, pool, days):
        use = {sd.pool: pool}
        if sd.exclude:
            use[sd.exclude[0]] = pools[sd.exclude[0]]
        _, Z, _, _ = S7.run([("x", sd)], use, slate, 10, days)
        return {e: {k: Z[e][k].sum(0) for k in "SNCW"} for e in ("today", "paid")}

    def windows(Z, days, era="today"):
        dd = np.array(days); out = {}
        for w, a, b in EW:
            m = (dd >= a) & (dd <= b)
            s = Z[era]["S"][:, m].sum() if m.any() else 0
            if s > 0:
                out[w] = [float(Z[era]["N"][:, m].sum() / s), float(Z[era]["C"][:, m].sum() / len(Z[era]["C"]))]
        return out

    def full(sd, pool, days, **tag):
        Z = settle_set(sd, pool, days); dd = np.array(days); one = np.array([slate.get(x, 0) <= 1 for x in days])
        for era in (("today", "paid") if sd.app == "underdog" else ("today",)):
            z = Z[era]
            for per, a, b in S7.PER:
                m = (dd >= a) & (dd <= b)
                if m.any() and (z["S"][:, m] > 0).any():
                    r = S7.summarize(dd[m], one[m], z["S"][:, m], z["N"][:, m], z["C"][:, m], z["W"][:, m])
                    if r:
                        emit("el_risk", era=era, per=per, **tag, **r)

    for sname, sd in S7.defs().items():
        raw = pools.get(sd.pool, {})
        days = sorted(raw)
        if not days:
            emit("el_match", set=sname, legs=0); continue
        rows = {d: np.array([at.get((l.app, d, l.nk, l.prop, round(l.line, 2), l.side), -1) for l in raw[d]], dtype=int) for d in days}
        allr = np.concatenate([rows[d] for d in days])
        new = [d for d in days if d >= "2026-10-01"]
        oldr = np.concatenate([rows[d] for d in days if d < "2026-10-01"] or [np.zeros(0, int)])
        newr = np.concatenate([rows[d] for d in new] or [np.zeros(0, int)])
        emit("el_match", set=sname, legs=len(allr), match=float((allr >= 0).mean()), match26=float((newr >= 0).mean()) if len(newr) else None,
             match_old=float((oldr >= 0).mean()) if len(oldr) else None, days=len(days), days26=len(new))
        base = {False: windows(settle_set(sd, raw, days), days)}
        if new:
            base[True] = windows(settle_set(sd, raw, new), new)
        emit("el_base", set=sname, win=base[False], win26=base.get(True))
        res = []
        for j, cond in enumerate(names):
            flag = {d: np.where(rows[d] >= 0, FM[j][rows[d]], False) for d in days}
            has_old = any(flag[d].any() for d in days if d < "2026-10-01")
            dl = days if has_old else new
            if not dl or not any(flag[d].any() for d in dl):
                continue
            for mode in ("keep", "drop", "first"):
                pool = {}
                for d in dl:
                    f = flag[d]; ls = raw[d]
                    if mode == "keep":
                        pool[d] = [l for l, x in zip(ls, f) if x]
                    elif mode == "drop":
                        pool[d] = [l for l, x in zip(ls, f) if not x]
                    else:
                        pool[d] = [l for l, x in zip(ls, f) if x] + [l for l, x in zip(ls, f) if not x]
                if not any(pool.values()):
                    continue
                if all([l.key for l in pool[d][:sd.n]] == [l.key for l in raw[d][:sd.n]] for d in dl):
                    continue                                                # the set would pick the same legs
                win = windows(settle_set(sd, pool, dl), dl)
                ref = base[not has_old]
                gain = {w: win[w][0] - ref[w][0] for w in win if w in ref}
                res.append((cond, mode, has_old, win, gain))
                emit("elected", set=sname, cond=cond, mode=mode, fam=C[cond][0], hist=has_old, win=win, gain=gain)
        # walk-forward: the best variant of the first window, read on the second
        for tag, a, b, hist in (("dev>val", "dev", "val", True), ("h1>h2", "h1", "h2", None)):
            cs = [r for r in res if (hist is None or r[2]) and a in r[4] and b in r[4] and r[3][a][1] >= 8]
            if not cs:
                continue
            cs.sort(key=lambda r: -r[4][a])
            top = cs[:10]
            emit("el_wf", set=sname, split=tag, variants=len(cs), pick=f"{top[0][1]} {top[0][0]}", first_gain=top[0][4][a], confirm_gain=top[0][4][b],
                 confirm_roi=top[0][3][b][0], confirm_slips=top[0][3][b][1], top10_confirm_gain=float(np.mean([r[4][b] for r in top])),
                 top10_pos=int(sum(r[4][b] > 0 for r in top)))
        # full risk rows: variants that improve every window they have, best worst-case gain first
        good = [r for r in res if all(w in r[4] and r[4][w] > 0 for w in (("h1", "h2") + (("dev", "val") if r[2] else ()))) and r[3]["t26"][1] >= 20]
        good.sort(key=lambda r: -min(r[4][w] for w in ("h1", "h2") + (("dev", "val") if r[2] else ())))
        emit("el_good", set=sname, n=len(good), of=len(res))
        full(sd, raw, days, set=sname, variant="plain")
        for r in good[:3]:
            cond, mode = r[0], r[1]; j = names.index(cond)
            pool = {}
            for d in (days if r[2] else new):
                f = np.where(rows[d] >= 0, FM[j][rows[d]], False); ls = raw[d]
                on = [l for l, x in zip(ls, f) if x]; off = [l for l, x in zip(ls, f) if not x]
                pool[d] = on if mode == "keep" else off if mode == "drop" else on + off
            full(sd, pool, days if r[2] else new, set=sname, variant=f"{mode} {cond}")
        _store()
        log("elected", sname, len(res), len(good))
    _store(); log("DONE elected")


def _store():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as c, c.cursor() as cur:
        if not getattr(_store, "n", 0):
            cur.execute(f"DROP TABLE IF EXISTS {S}x2_move9_elected")
            cur.execute(f"CREATE TABLE {S}x2_move9_elected (id serial, section text, data jsonb)")
        rows = OUT[getattr(_store, "n", 0):]
        with cur.copy(f"COPY {S}x2_move9_elected (section, data) FROM STDIN") as cp:
            for r in rows:
                cp.write_row(r)
        _store.n = len(OUT)


if __name__ == "__main__":
    main_elected() if os.environ.get("ELECTED") else main()
