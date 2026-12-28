#!/usr/bin/env python3
"""X2 MIN10: can a pre-tip model cut the minutes error, and does ROI follow? Research only, paper only, NBA.
Strictly walk-forward (month m trained on dates before month m). Reads nba_research / nba_stats / nba_daily / nba_market;
writes only nba_research.x2_min10_out. Reuses HEAD10 leg universe and SLATE8 builder by import (nothing edited).
Information sets: CUT = stamped at or before the baseline DAY cut-off; WIN = CUT + window-time spread/total and sportsbook
prop lines, applied only to legs captured at or after those stamps. T30 / GAME oracles are hindsight DIAGNOSTICS only.
Run: nba-research-run.yml script=research_x2_min10.py"""
import json, os, subprocess, sys, time, hashlib
if not os.environ.get("MOCK"):
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0"])
import numpy as np
import pandas as pd
import lightgbm as lgb

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_head10b as HB          # noqa: E402  (patches HEAD10: product scope, PrizePicks 26-27 special=3)
import research_x2_head10 as H            # noqa: E402
import research_x2_slate7 as S7           # noqa: E402
import research_x2_slate8 as S8           # noqa: E402

T0 = time.time()
OUT, CONN = [], None
G_TOP, G_SET, NPERM = int(os.environ.get("G_TOP", "12")), int(os.environ.get("G_SET", "40")), int(os.environ.get("NPERM", "60"))
NS = "nba_research."
APPS = H.APPS


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r))))
    print("ROW", section, OUT[-1][1], flush=True)


def save():
    with CONN.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_min10_out")
        cur.execute("CREATE TABLE nba_research.x2_min10_out (id serial, section text, data jsonb)")
        with cur.copy("COPY nba_research.x2_min10_out (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)


q = lambda s: H._q_plain(s)


def months(a="2024-10-01", b="2027-01-01"):
    ms = [str(x)[:10] for x in pd.date_range(a, b, freq="MS")]
    return [(x, y) for x, y in zip(ms, ms[1:]) if not ("2026-07-01" <= x < "2026-10-01")]


def monthly(sql):
    out = [q(sql.format(a=a, b=b)) for a, b in months()]
    return pd.concat([x for x in out if len(x)], ignore_index=True)


def season(d):
    return "24-25" if d < "2025-07-01" else "25-26" if d < "2026-07-01" else "26-27"


def period(d):
    return "dev" if d <= "2026-01-31" else "val" if d < "2026-07-01" else "26-27"


PERIODS = ["dev", "val", "26-27"]


def boot(num, den, num2=None, B=2000):
    """day-clustered bootstrap of sum(num)/sum(den), or of the difference (num-num2)/den."""
    rng = np.random.default_rng(3)
    d = num if num2 is None else num - num2
    ix = rng.integers(0, len(d), (B, len(d)))
    a = d[ix].sum(1) / np.maximum(den[ix].sum(1), 1e-9)
    return [float(d.sum() / max(den.sum(), 1e-9)), float(np.quantile(a, .025)), float(np.quantile(a, .975))]


# ------------------------------------------------------------------ data
def load_base():
    b = monthly("""SELECT d.game_date::text d, d.player_id::bigint pid, d.game_id::bigint gid, d.team_id::bigint tid, d.opp_id::bigint opp, d.home::int home,
 d.src::int src, coalesce(d.status::text,'') status, d.exp_out::int exp_out, d.missed::float8 missed, d.p_play::float8 p_play, d.exp_min::float8 exp_min,
 d.min_q10::float8 q10, d.min_q90::float8 q90, d.min_sd::float8 min_sd, c.exp_min::float8 core_min, extract(epoch from d.cut_at)::float8 cut
 FROM nba_research.x2_baseline_v2_rows d LEFT JOIN nba_research.x2_baseline_v2_rows c ON c.game_date=d.game_date AND c.layer='C' AND c.player_id=d.player_id
 AND c.game_id=d.game_id AND c.team_id=d.team_id WHERE d.layer='D' AND d.game_date>='{a}' AND d.game_date<'{b}'
 AND c.game_date>='{a}' AND c.game_date<'{b}'""")
    b = b.sort_values(["d", "pid", "status"]).drop_duplicates(["d", "pid"], keep="first").reset_index(drop=True)
    return b


def load_log():
    cols = "nba_player_id::bigint pid, game_id::bigint gid, right(team_id,10)::bigint tid, game_date::text d, min::float8 mn, pf::float8 pf, pts::float8 pts, reb::float8 reb, ast::float8 ast"
    g = pd.concat([q(f"SELECT {cols} FROM nba_stats.player_game_log{s} WHERE min>0 AND game_date>='2023-10-01'") for s in ("", "_postseason")], ignore_index=True)
    st = pd.concat([q(f"SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, max(is_starter)::int starter FROM nba_stats.player_game_starter_status{s} GROUP BY 1,2")
                    for s in ("", "_postseason")]).drop_duplicates(["pid", "gid"])
    t = pd.concat([q(f"SELECT nba_team_id::bigint tid, game_id::bigint gid, plus_minus::float8 pm FROM nba_team.team_game_log{s} WHERE game_date>='2023-10-01'")
                   for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["tid", "gid"])
    g = g.drop_duplicates(["pid", "gid"]).merge(st, on=["pid", "gid"], how="left")
    g["starter"] = g.starter.fillna(0).astype(float)
    return g.sort_values(["pid", "d"]).reset_index(drop=True), t


def history_features(g):
    """one row per appearance: state AFTER that game (used only for strictly later dates)."""
    g = g.copy()
    g["season"] = g.d.map(lambda d: int(d[:4]) - (d[5:] < "07-01"))
    tg = g[["tid", "d", "season"]].drop_duplicates().sort_values(["tid", "d"])
    tg["tno"] = tg.groupby(["tid", "season"]).cumcount()
    g = g.merge(tg[["tid", "d", "tno"]], on=["tid", "d"], how="left").sort_values(["pid", "d"]).reset_index(drop=True)
    p = g.groupby("pid", sort=False)
    F = g[["pid", "d", "tid", "season", "tno"]].copy()
    F["h_min1"] = g.mn
    for hl in (1, 2, 3, 5, 10, 20):
        F[f"h_ew{hl}"] = p.mn.transform(lambda s: s.ewm(halflife=hl).mean())
    for w in (5, 10):
        F[f"h_mean{w}"] = p.mn.transform(lambda s: s.rolling(w, min_periods=1).mean())
    F["h_med10"] = p.mn.transform(lambda s: s.rolling(10, min_periods=1).median())
    F["h_sd10"] = p.mn.transform(lambda s: s.rolling(10, min_periods=2).std())
    F["h_max10"] = p.mn.transform(lambda s: s.rolling(10, min_periods=1).max())
    F["h_min10"] = p.mn.transform(lambda s: s.rolling(10, min_periods=1).min())
    F["h_st1"] = g.starter
    F["h_st5"] = p.starter.transform(lambda s: s.rolling(5, min_periods=1).mean())
    F["h_st20"] = p.starter.transform(lambda s: s.rolling(20, min_periods=1).mean())
    g["pf36"] = g.pf * 36 / np.maximum(g.mn, 8)
    g["ft"] = (g.pf >= 5).astype(float)
    F["h_pf36"] = g.groupby("pid").pf36.transform(lambda s: s.ewm(halflife=10).mean())
    F["h_foulout"] = g.groupby("pid").ft.transform(lambda s: s.rolling(30, min_periods=1).mean())
    gap = (g.tno - p.tno.shift(1) - 1).where((p.season.shift(1) == g.season) & (p.tid.shift(1) == g.tid))
    ret = (gap >= 3)
    block = ret.astype(int).groupby(g.pid).cumsum()
    F["h_since_ret"] = g.groupby([g.pid, block]).cumcount().astype(float)
    F.loc[block == 0, "h_since_ret"] = 40.0
    F["h_gap_last"] = gap.groupby([g.pid, block]).transform("first").fillna(0)
    F["h_games"] = p.cumcount().clip(upper=300).astype(float)
    for s in ("pts", "reb", "ast"):
        num = g.groupby("pid")[s].transform(lambda x: x.ewm(halflife=15).mean())
        den = p.mn.transform(lambda x: x.ewm(halflife=15).mean())
        F[f"rate_{s}"] = num / np.maximum(den, 1)
    # team rotation habits after each team game
    T = []
    for (tid, se), x in g.groupby(["tid", "season"]):
        x = x.sort_values("d")
        days = x.d.unique()
        by = {d: y for d, y in x.groupby("d")}
        prev_st, hist = None, []
        for d in days:
            y = by[d]
            stt = set(y.pid[y.starter > 0])
            churn = 0.0 if prev_st is None or not stt else len(stt - prev_st) / max(1, len(stt))
            prev_st = stt
            top = np.sort(y.mn.values)[::-1]
            hist.append((int((y.mn >= 10).sum()), float(top[:5].sum()), float(np.std(top[:9])), churn))
            h = np.array(hist[-8:])
            T.append((tid, d, h[:, 0].mean(), h[:, 1].mean(), h[:, 2].mean(), h[:, 3].mean()))
    T = pd.DataFrame(T, columns=["tid", "d", "t_rot", "t_top5", "t_sd9", "t_churn"])
    return F, T


def asof_join(rows, F, by):
    r = rows.copy()
    r["_t"] = pd.to_datetime(r.d)
    f = F.copy()
    f["_t"] = pd.to_datetime(f.d)
    f = f.drop(columns=["d"]).rename(columns={c: "h_" + c for c in ("tid", "season", "tno") if c in f.columns and by == "pid"})
    out = pd.merge_asof(r.sort_values("_t"), f.sort_values("_t"), on="_t", by=by, allow_exact_matches=False)
    return out.drop(columns=["_t"])


def load_injury(B, names, X):
    """reason class at the cut and status in the morning (published <= 11:00 ET) for the player himself."""
    z = monthly("""SELECT game_date::text d, player_name nm, left(status,1) s, coalesce(reason_class,'') rc, split_part(source_url,'Report_',2) f
 FROM nba_daily.injury_report_snapshots WHERE game_date>='{a}' AND game_date<'{b}' AND player_name<>'' AND player_name IS NOT NULL""")
    fs = pd.Series(z.f.unique())
    z["ts"] = z.f.map(dict(zip(fs, X.publish_utc(fs))))
    z = z[z.ts.notna()].copy()
    z["ts"] = (z.ts - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    nm = {x: names.get(X.nkey(" ".join(reversed(x.split(",", 1))))) for x in z.nm.dropna().unique() if "," in x}
    z["pid"] = z.nm.map(nm)
    z = z[z.pid.notna()].copy()
    z["pid"] = z.pid.astype("int64")
    cuts = B.groupby("d").cut.min()
    z["cut"] = z.d.map(cuts)
    z = z[z.ts <= z.cut].sort_values(["d", "pid", "ts"])
    last = z.drop_duplicates(["d", "pid"], keep="last")[["d", "pid", "rc", "ts", "cut"]]
    am = pd.to_datetime(z.d + " 11:00").dt.tz_localize("America/New_York").dt.tz_convert("UTC")
    z["am"] = (am - pd.Timestamp("1970-01-01", tz="UTC")).dt.total_seconds()
    morn = z[z.ts <= z.am].drop_duplicates(["d", "pid"], keep="last")[["d", "pid", "s"]].rename(columns={"s": "am_status"})
    out = last.merge(morn, on=["d", "pid"], how="left")
    out["rep_age_h"] = (out.cut - out.ts) / 3600
    return out[["d", "pid", "rc", "am_status", "rep_age_h"]]


def load_game_lines(B):
    s = q("""SELECT game_date::text d, game_id::bigint gid, spread_home::float8 sp, total::float8 tot, extract(epoch from line_ts_utc)::float8 lts,
 extract(epoch from tip_utc)::float8 tip FROM nba_research.x2_signals_game WHERE line_ts_utc IS NOT NULL""")
    return s.drop_duplicates("gid")


def load_book(B, names, X):
    """window-time sportsbook main lines (median over books) for points / rebounds / assists / PRA."""
    out = []
    for a, b in months():
        if a < "2026-07-01":
            cond = "snapshot_label='window'"
        else:
            cond = """snapshot_label IN ('morning','routine','window') AND snapshot_ts <=
 ((game_date + time '17:50') AT TIME ZONE 'America/New_York')"""
        x = q(f"""WITH x AS (SELECT DISTINCT ON (game_date,bookmaker,player,market_key) game_date, player, market_key mk, line, extract(epoch from snapshot_ts) ts
 FROM nba_market.board_snapshots WHERE game_date>='{a}' AND game_date<'{b}' AND {cond} AND side='Over'
 AND market_key IN ('player_points','player_rebounds','player_assists','player_points_rebounds_assists')
 AND (commence_time IS NULL OR snapshot_ts<commence_time) ORDER BY game_date,bookmaker,player,market_key,snapshot_ts DESC)
 SELECT game_date::text d, player, mk, percentile_cont(0.5) WITHIN GROUP (ORDER BY line)::float8 line, max(ts)::float8 ts, count(*) nb FROM x GROUP BY 1,2,3""")
        if len(x):
            out.append(x)
        log("book", a, len(x))
    z = pd.concat(out, ignore_index=True)
    nm = {p: names.get(X.nkey(p)) for p in z.player.unique()}
    z["pid"] = z.player.map(nm)
    z = z[z.pid.notna()].copy()
    z["pid"] = z.pid.astype("int64")
    w = z.pivot_table(index=["d", "pid"], columns="mk", values="line", aggfunc="median")
    w.columns = [c.replace("player_", "bk_") for c in w.columns]
    w["book_ts"] = z.groupby(["d", "pid"]).ts.max()
    w["bk_n"] = z.groupby(["d", "pid"]).nb.mean()
    return w.reset_index()


def stored_minutes():
    a = monthly("SELECT game_date::text d, player_id::bigint pid, e_min::float8 av0 FROM nba_research.x2_avail_minutes WHERE cut=0 AND game_date>='{a}' AND game_date<'{b}'")
    l = monthly("SELECT game_date::text d, player_id::bigint pid, e_min::float8 lt11 FROM nba_research.x2_late_minutes WHERE cut='c1100' AND game_date>='{a}' AND game_date<'{b}'")
    m = monthly("SELECT game_date::text d, player_id::bigint pid, min_q50::float8 mr50, min_q90::float8 mr90, p_up4::float8 mr_up, p_dn4::float8 mr_dn FROM nba_research.x2_minrisk_scores WHERE game_date>='{a}' AND game_date<'{b}'")
    return [x.drop_duplicates(["d", "pid"]) for x in (a, l, m)]


def build_rows():
    try:
        import numba  # noqa: F401
    except ImportError:
        import types
        m = types.ModuleType("numba"); m.njit = lambda *a, **k: a[0] if a and callable(a[0]) else (lambda f: f); sys.modules["numba"] = m
    import x2_bv2_core as X
    B = load_base(); log("base", len(B))
    g, tl = load_log(); log("log", len(g))
    F, T = history_features(g); log("history features")
    p = q("SELECT nba_player_id::bigint pid, left(position,1) pos FROM nba_ref.players WHERE position IS NOT NULL AND nba_player_id IS NOT NULL").drop_duplicates("pid")
    B["pos"] = B.pid.map(dict(zip(p.pid, p.pos))).map({"G": 1.0, "F": 2.0, "C": 3.0}).fillna(2.0)
    R = asof_join(B, F, "pid")
    R = asof_join(R, T, "tid")
    R["rest_d"] = np.nan
    last = g[["pid", "d"]].copy(); last["last_d"] = last.d
    R = asof_join(R.drop(columns=["rest_d"]), last[["pid", "d", "last_d"]], "pid")
    R["rest_d"] = (pd.to_datetime(R.d) - pd.to_datetime(R.last_d)).dt.days.clip(upper=60)
    sch = B[["tid", "d"]].drop_duplicates().sort_values(["tid", "d"])
    sch["dt"] = pd.to_datetime(sch.d)
    sch["b2b"] = (sch.groupby("tid").dt.diff().dt.days == 1).astype(float)
    sch["g7"] = sch.groupby("tid")["dt"].transform(lambda s: pd.Series(1.0, index=pd.DatetimeIndex(s.values)).rolling("7D").sum().values)
    R = R.merge(sch[["tid", "d", "b2b", "g7"]], on=["tid", "d"], how="left")
    R["newteam"] = (R.h_tid != R.tid).astype(float)
    R["month"] = R.d.str[5:7].astype(float)
    R["tno_now"] = R.h_tno.where(R.h_season.notna())
    # teammates at the cut: who is listed out / questionable, who returns
    R = R.sort_values(["d", "tid", "pid"]).reset_index(drop=True)
    w = R.h_ew10.fillna(R.exp_min)
    out = (R.exp_out == 1) | R.status.isin(["O", "D"])
    fade = np.clip(1 - np.maximum(R.missed.fillna(0), 0) / 15, 0, 1)
    R["_vo"] = w * out * fade * (w >= 8)
    R["_vq"] = w * (R.status == "Q")
    R["_ret"] = w * (~out) * (R.missed.fillna(0).between(1, 15))
    R["_act"] = R.exp_min * (~out) * R.p_play.fillna(1)
    R["_stout"] = out * fade * R.h_st5.fillna(0)
    key = [R.d, R.tid]
    for c, n in (("_vo", "vac"), ("_vq", "vacq"), ("_ret", "ret"), ("_stout", "stout")):
        R[n] = R.groupby(key)[c].transform("sum") - R[c]
        R[n + "_pos"] = R.groupby([R.d, R.tid, R.pos])[c].transform("sum") - R[c]
    R["act_sum"] = R.groupby(key)["_act"].transform("sum")
    R["share240"] = R.exp_min * 240 / np.maximum(R.act_sum, 120)
    R["rank_team"] = R.assign(v=R.exp_min.where(~out, -1)).groupby(["d", "tid"]).v.rank(ascending=False, method="first")
    R["rank_pos"] = R.assign(v=R.exp_min.where(~out, -1)).groupby(["d", "tid", "pos"]).v.rank(ascending=False, method="first")
    R = R.drop(columns=["_vo", "_vq", "_ret", "_act", "_stout"])
    # surprise history: actual minus the baseline on earlier dates
    R = R.merge(g[["pid", "gid", "mn", "starter", "pf"]], on=["pid", "gid"], how="left")
    R = R.sort_values(["pid", "d"]).reset_index(drop=True)
    R["_res"] = (R.mn - R.exp_min).where(R.exp_out == 0)
    hist = R.loc[R["_res"].notna(), ["pid", "d", "_res"]].copy()
    hp = hist.groupby("pid")["_res"]
    for w_ in (3, 10, 30):
        hist[f"sur{w_}"] = hp.transform(lambda s: s.rolling(w_, min_periods=1).mean())
    hist["asur10"] = hist["_res"].abs().groupby(hist.pid).transform(lambda s: s.rolling(10, min_periods=1).mean())
    R = asof_join(R, hist.drop(columns=["_res"]), "pid")
    R = R.drop(columns=["_res"])
    names = X.load_names(H.CONN); log("names", len(names))
    inj = load_injury(B, names, X); log("injury", len(inj))
    R = R.merge(inj, on=["d", "pid"], how="left")
    for k in ("back", "concussion", "gleague_two_way", "hand_wrist", "illness", "joint", "management", "personal", "reconditioning", "rest", "soft_tissue", "surgery"):
        R["rc_" + k] = (R.rc == k).astype(float)
    code = {"": 0.0, "A": 1.0, "P": 2.0, "Q": 3.0, "D": 4.0, "O": 5.0, "N": 6.0}
    R["st_code"] = R.status.map(code).fillna(0)
    R["am_code"] = R.am_status.map(code).fillna(0)
    R["st_change"] = R.st_code - R.am_code
    for c, n in zip(stored_minutes(), ("avail", "late", "minrisk")):
        R = R.merge(c, on=["d", "pid"], how="left"); log("stored", n, len(c))
    for c in ("av0", "lt11", "mr50"):
        R[c + "_d"] = R[c] - R.exp_min
    s = load_game_lines(B)
    R = R.merge(s[["gid", "sp", "tot", "lts", "tip"]], on="gid", how="left")
    R["sp_team"] = np.where(R.home == 1, R.sp, -R.sp)
    cut_ok = R.lts <= R.cut
    R["spread_cut"] = R.sp_team.where(cut_ok); R["total_cut"] = R.tot.where(cut_ok)
    book = load_book(B, names, X); log("book rows", len(book))
    R = R.merge(book, on=["d", "pid"], how="left")
    R["spread_w"] = R.sp_team.where(R.lts < R.tip); R["total_w"] = R.tot.where(R.lts < R.tip)
    R["abs_spread_w"] = R.spread_w.abs()
    R["imp_team_w"] = R.total_w / 2 - R.spread_w / 2
    R["blow_x_start"] = R.abs_spread_w * R.h_st5
    for s_ in ("pts", "reb", "ast"):
        col = {"pts": "bk_points", "reb": "bk_rebounds", "ast": "bk_assists"}[s_]
        if col not in R:
            R[col] = np.nan
        R["imp_" + s_] = (R[col] / np.maximum(R["rate_" + s_], 0.02)).clip(0, 60) - R.exp_min
    if "bk_points_rebounds_assists" not in R:
        R["bk_points_rebounds_assists"] = np.nan
    R["imp_pra"] = (R.bk_points_rebounds_assists / np.maximum(R.rate_pts + R.rate_reb + R.rate_ast, .1)).clip(0, 60) - R.exp_min
    R["bk_has"] = R.bk_n.notna().astype(float)
    R["w_ts"] = np.fmax(R.book_ts.astype(float), R.lts.where(R.lts < R.tip).astype(float))
    return R.sort_values(["d", "pid"]).reset_index(drop=True), g, tl


HIST = ["h_min1", "h_ew1", "h_ew2", "h_ew3", "h_ew5", "h_ew10", "h_ew20", "h_mean5", "h_mean10", "h_med10", "h_sd10", "h_max10", "h_min10", "h_st1", "h_st5",
        "h_st20", "h_pf36", "h_foulout", "h_since_ret", "h_gap_last", "h_games"]
BASE = ["exp_min", "core_min", "q10", "q90", "min_sd", "p_play", "missed", "src", "home", "pos", "rest_d", "b2b", "g7", "newteam", "month", "tno_now",
        "t_rot", "t_top5", "t_sd9", "t_churn"]
INJ = ["st_code", "am_code", "st_change", "rep_age_h", "vac", "vac_pos", "vacq", "vacq_pos", "ret", "ret_pos", "stout", "stout_pos", "act_sum", "share240",
       "rank_team", "rank_pos"] + ["rc_" + k for k in ("back", "concussion", "gleague_two_way", "hand_wrist", "illness", "joint", "management", "personal",
                                                        "reconditioning", "rest", "soft_tissue", "surgery")]
SUR = ["sur3", "sur10", "sur30", "asur10"]
CUTG = ["spread_cut", "total_cut"]
STACK = ["av0_d", "lt11_d", "mr50_d", "mr90", "mr_up", "mr_dn"]
WIN = ["spread_w", "total_w", "abs_spread_w", "imp_team_w", "blow_x_start", "imp_pts", "imp_reb", "imp_ast", "imp_pra", "bk_has", "bk_n"]
FS = {"A": HIST + BASE + INJ + SUR + CUTG, "B": HIST + BASE + INJ + SUR + CUTG + STACK, "C": HIST + BASE + INJ + SUR + CUTG + STACK + WIN}


def gbm(X, y, Xt, obj, alpha=None, rounds=350, w=None):
    p = dict(objective=obj, learning_rate=.02, num_leaves=15, min_data_in_leaf=300, feature_fraction=.7, bagging_fraction=.8, bagging_freq=1,
             lambda_l2=5.0, seed=7, deterministic=True, force_col_wise=True, verbosity=-1, num_threads=os.cpu_count())
    if alpha is not None:
        p["alpha"] = alpha
    m = lgb.train(p, lgb.Dataset(X, y, weight=w, free_raw_data=False), rounds)
    return m.predict(Xt), m


def ridge(X, y, Xt, lam=30.0):
    mu = np.nanmean(X, 0); mu = np.where(np.isfinite(mu), mu, 0)
    f = lambda Z: np.where(np.isfinite(Z), Z, mu)
    A, At = f(X), f(Xt)
    sd = A.std(0); sd[sd == 0] = 1
    A = np.column_stack([np.ones(len(A)), (A - mu) / sd]); At = np.column_stack([np.ones(len(At)), (At - mu) / sd])
    R = lam * np.eye(A.shape[1]); R[0, 0] = 0
    b = np.linalg.solve(A.T @ A + R, A.T @ y)
    return At @ b


VARS = ["recal", "ridgeA", "l1A", "l2A", "l1B", "l2B", "l1C", "l2C"]
ORAC = ["t30", "game"]


def oracle_features(R, g, tl):
    """hindsight only: who started, who sat (knowable about 30 minutes before tip) and what happened in the game."""
    act = R.mn.notna()
    w = R.h_ew10.fillna(R.exp_min)
    dnp = (~act) & (w >= 8) & (R.p_play.fillna(0) > 0)
    R["_d"] = w * dnp
    early = act & (R.mn < .5 * R.exp_min) & (R.exp_min >= 18)
    R["_e"] = (R.exp_min - R.mn).clip(lower=0) * early
    for c, n in (("_d", "or_dnp"), ("_e", "or_exit")):
        R[n] = R.groupby(["d", "tid"])[c].transform("sum") - R[c]
        R[n + "_pos"] = R.groupby(["d", "tid", "pos"])[c].transform("sum") - R[c]
    R["or_start"] = R.starter
    R["or_start_d"] = R.starter - R.h_st5
    gm = g.groupby(["gid", "tid"]).mn.sum()
    ot = (gm.groupby("gid").mean() > 245).astype(float)
    R["or_ot"] = R.gid.map(ot)
    pm = tl.set_index(["gid", "tid"]).pm
    R["or_margin"] = pm.reindex(pd.MultiIndex.from_frame(R[["gid", "tid"]])).values
    R["or_amargin"] = R.or_margin.abs()
    R["or_blow_st"] = R.or_amargin * R.h_st5
    R["or_pf"] = R.pf
    return R.drop(columns=["_d", "_e"])


T30 = ["or_start", "or_start_d", "or_dnp", "or_dnp_pos"]
GAME = ["or_exit", "or_exit_pos", "or_ot", "or_margin", "or_amargin", "or_blow_st", "or_pf"]


def walk(R):
    R["ym"] = R.d.str[:7]
    act = R.mn.notna() & (R.exp_out == 0)
    y = (R.mn - R.exp_min).values
    for v in VARS + ORAC + ["q10C", "q25C", "q50C", "q75C", "q90C"]:
        R["p_" + v] = np.nan
    mats = {k: R[v].astype(float).values for k, v in FS.items()}
    mats["t30"] = R[FS["B"] + T30].astype(float).values
    mats["game"] = R[FS["B"] + T30 + GAME].astype(float).values
    imp = None
    for m in sorted(R.ym.unique()):
        tr = (act & (R.d < m + "-01")).values
        te = ((R.ym == m) & (R.exp_out == 0)).values
        if tr.sum() < 3000 or not te.any():
            continue
        day = pd.to_datetime(R.d[tr]).values
        w = .5 ** ((np.datetime64(m + "-01") - day).astype("timedelta64[D]").astype(float) / 500)
        e = R.exp_min.values
        put = lambda name, d: R.__setitem__("p_" + name, np.where(te, np.nan_to_num(full(d)), R["p_" + name]))

        def full(d, te=te):
            z = np.full(len(R), np.nan); z[te] = np.clip(e[te] + d, 0, 48); return z
        A = np.column_stack([np.ones(tr.sum()), e[tr]])
        coef = np.linalg.lstsq(A * w[:, None] ** .5, y[tr] * w ** .5, rcond=None)[0]
        put("recal", coef[0] + coef[1] * e[te])
        put("ridgeA", ridge(mats["A"][tr], y[tr], mats["A"][te]))
        for f in ("A", "B", "C"):
            put("l1" + f, gbm(mats[f][tr], y[tr], mats[f][te], "regression_l1", w=w)[0])
            pred, mod = gbm(mats[f][tr], y[tr], mats[f][te], "regression", w=w)
            put("l2" + f, pred)
            if f == "C":
                imp = pd.Series(mod.feature_importance("gain"), FS[f])
        for a in (10, 25, 50, 75, 90):
            put(f"q{a}C", gbm(mats["C"][tr], y[tr], mats["C"][te], "quantile", alpha=a / 100, w=w, rounds=300)[0])
        for f in ORAC:
            put(f, gbm(mats[f][tr], y[tr], mats[f][te], "regression", w=w)[0])
        log("fit", m, int(tr.sum()), int(te.sum()))
    if imp is not None:
        emit("importance", top=(imp / imp.sum()).sort_values(ascending=False).head(20).round(3).to_dict())
    return R


# ------------------------------------------------------------------ Q2 / Q4: minutes error
def minute_tables(R, played_keys):
    E = R[(R.mn.notna()) & (R.exp_out == 0) & R.p_recal.notna()].copy()
    E["season"] = E.d.map(season); E["per"] = E.d.map(period)
    E["last5"] = E.h_mean5.fillna(E.exp_min)
    E["leg"] = [(d, p) in played_keys["any"] for d, p in zip(E.d, E.pid)]
    E["top"] = [(d, p) in played_keys["top"] for d, p in zip(E.d, E.pid)]
    cols = {"baseline": "exp_min", "last5": "last5"}
    cols.update({v: "p_" + v for v in VARS + ORAC})
    for scope, mask in (("all", E.exp_min > 0), ("has_leg", E.leg), ("top10_leg", E.top), ("exp20plus", E.exp_min >= 20)):
        for grp, key in (("season", "season"), ("period", "per")):
            for s, x in E[mask].groupby(key):
                days = x.groupby("d").size()
                n = days.values.astype(float)
                base_ae = (x.mn - x.exp_min).abs().groupby(x.d).sum().values
                base_se = ((x.mn - x.exp_min) ** 2).groupby(x.d).sum().values
                for name, c in cols.items():
                    err = x[c] - x.mn
                    ae = err.abs().groupby(x.d).sum().values
                    se = (err ** 2).groupby(x.d).sum().values
                    emit("minerr", scope=scope, by=grp, key=s, model=name, n=len(x), mae=float(ae.sum() / n.sum()), rmse=float((se.sum() / n.sum()) ** .5),
                         bias=float(err.mean()), dmae=boot(ae, n, base_ae), dse_pct=float(se.sum() / base_se.sum() - 1))
    # distribution
    for s, x in E[E.p_q10C.notna()].groupby("per"):
        def pin(c, a):
            d = x.mn - x[c]
            return float(np.maximum(a * d, (a - 1) * d).mean())
        emit("dist", per=s, pin10_new=pin("p_q10C", .1), pin10_base=pin("q10", .1), pin90_new=pin("p_q90C", .9), pin90_base=pin("q90", .9),
             cover80_new=float(((x.mn >= x.p_q10C) & (x.mn <= x.p_q90C)).mean()), cover80_base=float(((x.mn >= x.q10) & (x.mn <= x.q90)).mean()),
             cover50_new=float(((x.mn >= x.p_q25C) & (x.mn <= x.p_q75C)).mean()), median_mae=float((x.mn - x.p_q50C).abs().mean()))
    # shuffle null: the model's correction moved to another player of the same day
    rng = np.random.default_rng(11)
    for v in ("l1B", "l1C"):
        for s, x in E.groupby("per"):
            d = (x["p_" + v] - x.exp_min).values
            code = pd.factorize(x.d)[0]
            base = x.exp_min.values; mn = x.mn.values
            real = np.abs(base + d - mn).mean() - np.abs(base - mn).mean()
            null = []
            for _ in range(200):
                order = np.lexsort((rng.random(len(x)), code))
                pos = np.argsort(np.argsort(code, kind="stable"), kind="stable")
                shuf = d[order][pos]
                null.append(np.abs(base + shuf - mn).mean() - np.abs(base - mn).mean())
            emit("shuffle_min", model=v, per=s, real=float(real), null_mean=float(np.mean(null)), null_min=float(np.min(null)),
                 p=float((1 + sum(n <= real for n in null)) / 201))
    # HEAD10 audit: what the 10% simulated signal is, and what drives the error it was allowed to see
    X = E[(E.season != "26-27") & (E.exp_min > 0)].copy()
    u = lambda a, b: np.array([int(hashlib.md5(f"{d}{p}".encode()).hexdigest()[a - 1:a + 6], 16) for d, p in zip(X.d, X.pid)]) / b
    z = np.sqrt(-2 * np.log(u(1, 268435456.0) + 1 / 268435457.0)) * np.cos(6.283185307 * u(9, 268435456.0))
    msd = np.maximum((X.q90 - X.q10) / 2.563, 1.0).values
    err = (X.mn - X.exp_min).values
    for r in (.05, .10, .25):
        sig = r * err + np.sqrt(r * (1 - r)) * msd * z
        c = np.polyfit(sig, err, 1)
        fit = np.polyval(c, sig)
        emit("audit_sim", r=r, r2=float(1 - ((err - fit) ** 2).sum() / ((err - err.mean()) ** 2).sum()),
             mae_before=float(np.abs(err).mean()), mae_after=float(np.abs(err - fit).mean()), rmse_before=float((err ** 2).mean() ** .5),
             rmse_after=float(((err - fit) ** 2).mean() ** .5))
    # share of squared error by what happened
    se = err ** 2
    cat = np.select([X.or_ot > 0, X.pf >= 5, (X.mn < .5 * X.exp_min) & (X.exp_min >= 18), X.or_amargin >= 18, X.or_dnp >= 15], ["overtime", "own foul trouble",
                    "early exit / benched", "blowout 18+", "teammate DNP 15+ min"], "none of these")
    for k in pd.unique(cat):
        emit("audit_cat", cat=k, share_rows=float((cat == k).mean()), share_sq_error=float(se[cat == k].sum() / se.sum()))
    return E


# ------------------------------------------------------------------ Q5: price, log loss, ranks, sets
def reprice(U, R):
    """p at the leg's line with the model's minutes (the stat mean scales with minutes); returns logit delta columns."""
    use = ["l2A", "l2B", "l2C", "t30"]
    k = U[["d", "pid", "prop", "line"]].dropna().drop_duplicates()
    k = k.merge(R[["d", "pid", "exp_min", "w_ts"] + ["p_" + v for v in use]], on=["d", "pid"])
    for v in use:
        k["r_" + v] = np.clip(k["p_" + v] / np.maximum(k.exp_min, 1), .4, 2.0).where(k.exp_min >= 3)
    with H.CONN.cursor() as cur:
        cur.execute("CREATE TEMP TABLE m10k (d date, pid bigint, prop text, line float8, ra float8, rb float8, rc float8, ro float8)")
        with cur.copy("COPY m10k FROM STDIN") as cp:
            for r in k[["d", "pid", "prop", "line"] + ["r_" + v for v in use]].itertuples(index=False):
                cp.write_row((r[0], int(r[1]), r[2], float(r[3])) + tuple(None if x != x else float(x) for x in r[4:]))
        cur.execute("CREATE INDEX ON m10k (d, pid)")
        cur.execute("ANALYZE m10k")
    px = []
    for a, b in months("2024-10-01", "2027-01-01"):
        f = lambda c: f"CASE WHEN m.{c} IS NULL OR m.prop LIKE '%double%' OR m.prop LIKE 'quarters%' THEN NULL ELSE (nba_research.x2_bv2_px(v.dist, v.mean::float8*m.{c}, v.phi, m.line, v.g))[1:2] END {c}"
        x = q(f"""SELECT DISTINCT ON (m.d,m.pid,m.prop,m.line) m.d::text d, m.pid, m.prop, m.line, {f('ra')}, {f('rb')}, {f('rc')}, {f('ro')},
 (nba_research.x2_bv2_px(v.dist, v.mean::float8, v.phi, m.line, v.g))[1:2] p0
 FROM m10k m LEFT JOIN nba_research.x2_baseline_v2_alias al ON al.app_prop=m.prop
 JOIN nba_research.x2_baseline_v2_v v ON v.game_date=m.d AND v.layer='D' AND v.player_id=m.pid AND v.prop=coalesce(al.prop,m.prop)
 WHERE m.d>='{a}' AND m.d<'{b}' AND v.game_date>='{a}' AND v.game_date<'{b}' ORDER BY m.d,m.pid,m.prop,m.line,(coalesce(v.status,'')='X')""")
        if len(x):
            px.append(x)
        log("reprice", a, len(x))
    px = pd.concat(px, ignore_index=True)
    U = U.merge(px, on=["d", "pid", "prop", "line"], how="left")
    ts = monthly("""SELECT game_date::text d, app, name_key nk, prop, line::float8 line, side, extract(epoch from max(snapshot_ts))::float8 lts
 FROM nba_research.x2_legs WHERE game_date>='{a}' AND game_date<'{b}' AND is_alt IS NOT TRUE GROUP BY 1,2,3,4,5,6""")
    ts["line"] = ts.line.round(2); ts["side"] = ts.side.str.strip()
    U = U.merge(ts, on=["d", "app", "nk", "prop", "line", "side"], how="left")
    U = U.merge(R[["d", "pid", "w_ts"]].drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    pick = lambda c: np.array([np.nan if not isinstance(v, list) else float(v[0] if s == "O" else v[1]) for v, s in zip(U[c], U.side)])
    p0 = pick("p0")
    for c, name in (("ra", "A"), ("rb", "B"), ("rc", "C"), ("ro", "T30")):
        pn = pick(c)
        U["dl_" + name] = np.nan_to_num(H.lg(pn) - H.lg(p0))
        U.loc[np.isnan(pn) | np.isnan(p0), "dl_" + name] = 0.0
    late = U.lts.notna() & U.w_ts.notna() & (U.lts >= U.w_ts - 60)
    emit("window_cover", share_legs_after_window_stamp=float(late.mean()), by={s: float(late[U.season == s].mean()) for s in U.season.unique()})
    U["dl_C"] = np.where(late, U.dl_C, U.dl_B)
    U["dl_sim10"] = np.nan_to_num(H.lg(U.m10) - H.lg(U.pb))
    return U.drop(columns=["ra", "rb", "rc", "ro", "p0"])


def fit_b(U, dl):
    """walk-forward weight of the minutes delta in the score, per app (month m uses legs before m; shrunk to 0.5)."""
    b = np.full(len(U), 0.5)
    ym = U.d.str[:7].values
    for app in APPS:
        a = (U.app == app).values
        for m in sorted(set(ym[a])):
            tr = a & (ym < m) & U.y.notna().values & (dl != 0)
            te = a & (ym == m)
            if tr.sum() < 500:
                continue
            off, x, y = H.lg(U.p_win.values[tr]), dl[tr], U.y.values[tr]
            beta = .5
            for _ in range(20):
                p = H.il(off + beta * x)
                step = ((y - p) @ x - 5.0 * (beta - .5)) / ((p * (1 - p) * x * x).sum() + 5.0)
                beta += step
                if abs(step) < 1e-6:
                    break
            b[te] = beta
    return b


def ll_vec(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


SCORES = ["A_b1", "A_wf", "B_b1", "B_wf", "C_b1", "C_wf", "T30_b1", "T30_wf", "sim10_b1"]


def add_scores(U):
    for name in ("A", "B", "C", "T30", "sim10"):
        dl = U["dl_" + name].values
        U["s_" + name + "_b1"] = H.il(H.lg(U.p_win) + dl)
        if name != "sim10":
            b = fit_b(U, dl)
            U["s_" + name + "_wf"] = H.il(H.lg(U.p_win) + b * dl)
            U["b_" + name] = b
            emit("b_fit", model=name, last={a: float(x.sort_values("d")["b_" + name].iloc[-1]) for a, x in U.groupby("app")})
    return U


def logloss(U):
    T = U[U.y.notna()].copy()
    T["per"] = T.d.map(period)
    for scope, S in (("all", T), ("scope", T[T.scope])):
        for app in APPS + ["ALL"]:
            x0 = S if app == "ALL" else S[S.app == app]
            for per, x in x0.groupby("per"):
                if x.d.nunique() < 10:
                    continue
                n = x.groupby("d").size().values.astype(float)
                base = pd.Series(ll_vec(x.p_win.values, x.y.values), x.index).groupby(x.d).sum().values
                for sc in SCORES:
                    new = pd.Series(ll_vec(x["s_" + sc].values, x.y.values), x.index).groupby(x.d).sum().values
                    emit("logloss", scope=scope, app=app, per=per, score=sc, n=int(n.sum()), base=float(base.sum() / n.sum()), diff=boot(new, n, base))


def day_top(T, col, N=10):
    return H.top_by_day(T, col, N)


def slips_by_day(app, stru, k, D, days, G):
    S, Rr = np.zeros(len(days)), np.zeros(len(days))
    for j, d in enumerate(days):
        legs = D.get(d, [])
        if len(legs) < k:
            continue
        for g in range(G):
            n, r = H.day_slips(app, stru, k, legs, d, np.random.default_rng([g, j, k]))
            S[j] += n / G; Rr[j] += r / G
    return S, Rr


def topn(U):
    T = U[U.scope].copy()
    T["per"] = T.d.map(period)
    for app in APPS:
        for per, x in T[T.app == app].groupby("per"):
            days = sorted(x.d.unique())
            if len(days) < 10:
                continue
            res = {}
            for sc in ["p_win"] + ["s_" + s for s in SCORES]:
                D = day_top(x, sc)
                hit = np.array([[sum(l[5] == 1 for l in D.get(d, [])), sum(l[5] == l[5] for l in D.get(d, []))] for d in days], float)
                res[sc] = (D, hit)
            for stru, k in H.STRUCTS[app]:
                b = slips_by_day(app, stru, k, res["p_win"][0], days, G_TOP)
                for sc, (D, hit) in res.items():
                    S, Rr = b if sc == "p_win" else slips_by_day(app, stru, k, D, days, G_TOP)
                    if S.sum() == 0:
                        continue
                    on = (S > 0) & (b[0] > 0)
                    h0 = res["p_win"][1]
                    d_roi = None
                    if sc != "p_win" and on.sum() > 5:
                        rng = np.random.default_rng(3)
                        ix = rng.integers(0, on.sum(), (2000, on.sum()))
                        a1, n1, a0, n0 = Rr[on], S[on], b[1][on], b[0][on]
                        dd = a1[ix].sum(1) / n1[ix].sum(1) - a0[ix].sum(1) / n0[ix].sum(1)
                        d_roi = [float(a1.sum() / n1.sum() - a0.sum() / n0.sum()), float(np.quantile(dd, .025)), float(np.quantile(dd, .975))]
                    changed = np.mean([1 - len(set((l[0], l[1], l[2], round(l[3], 3), l[6]) for l in D.get(d, [])) &
                                                set((l[0], l[1], l[2], round(l[3], 3), l[6]) for l in res["p_win"][0].get(d, []))) / max(1, len(D.get(d, []))) for d in days])
                    emit("top10", app=app, per=per, structure=f"{k}{stru}", score=sc, days=int((S > 0).sum()), slips_day=float(S[S > 0].mean()),
                         hit=float(hit[:, 0].sum() / max(1, hit[:, 1].sum())), dhit=None if sc == "p_win" else boot(hit[:, 0], hit[:, 1])[0] - boot(h0[:, 0], h0[:, 1])[0],
                         roi=boot(Rr, S), droi=d_roi, changed=float(changed))
            log("top10", app, per)
        save()


def shuffle_rank(U, sc="C_wf"):
    """null: the score change moved to another leg of the same app and day."""
    T = U[U.scope & U.y.notna()].copy()
    T["delta"] = H.lg(T["s_" + sc]) - H.lg(T.p_win)
    T["per"] = T.d.map(period)
    rng = np.random.default_rng(5)
    code = pd.factorize(T.app + T.d)[0]
    pos = np.argsort(np.argsort(code, kind="stable"), kind="stable")
    base_ll = ll_vec(T.p_win.values, T.y.values)

    def stats(delta):
        p = H.il(H.lg(T.p_win.values) + delta)
        t = T.assign(v=p * T.m).sort_values(["app", "d", "v"], ascending=[True, True, False]).drop_duplicates(["app", "d", "nk"]).groupby(["app", "d"]).head(10)
        diff = ll_vec(p, T.y.values) - base_ll
        return {per: (float(diff[(T.per == per).values].mean()), float(t.y[t.per == per].mean())) for per in PERIODS if (T.per == per).any()}
    real = stats(T.delta.values)
    nulls = [stats(T.delta.values[np.lexsort((rng.random(len(T)), code))][pos]) for _ in range(NPERM)]
    for per in real:
        emit("shuffle_rank", score=sc, per=per, ll_real=real[per][0], ll_null=float(np.mean([n[per][0] for n in nulls])),
             p_ll=float((1 + sum(n[per][0] <= real[per][0] for n in nulls)) / (NPERM + 1)), hit_real=real[per][1],
             hit_null=float(np.mean([n[per][1] for n in nulls])), p_hit=float((1 + sum(n[per][1] >= real[per][1] for n in nulls)) / (NPERM + 1)))


# ------------------------------------------------------------------ elected sets
SETS = [("UV2", "UV 2-pick"), ("UVF4r", "UV Flex-4"), ("F2", "Fliff top-10"), ("F3", "Fliff favourites"), ("P5a", "PP anchor 3-Power"),
        ("P5b", "PP anchor 4-Flex"), ("S1", "Sleeper S1")]


def risk(S, N, days, win):
    """S, N, win: G x days."""
    out = dict(slips_day=float(S.sum(1).mean() / STAKE_[0] / max(1, (S.sum(0) > 0).sum())), roi=boot(N.mean(0), S.mean(0)))
    dd, run, dr, lose = [], [], [], []
    for g in range(len(S)):
        on = S[g] > 0
        c = np.cumsum(N[g][on])
        dd.append(float((np.maximum.accumulate(np.maximum(c, 0)) - c).max()) if len(c) else 0)
        best = cur = bd = cd = 0
        for n, w in zip(N[g][on], win[g][on]):
            cur = cur + 1 if n < -1e-9 else 0; best = max(best, cur)
            cd = cd + 1 if w == 0 else 0; bd = max(bd, cd)
        run.append(best); dr.append(bd); lose.append(float((N[g][on] < -1e-9).mean()) if on.any() else 0)
    out.update(maxdd=float(np.mean(dd)), lose_run=float(np.mean(run)), drought=float(np.mean(dr)), lose_days=float(np.mean(lose)), days=int((S.sum(0) > 0).sum()))
    return out


STAKE_ = [1.0]


def elected(U):
    fs = q("""SELECT variant, left(app,1) a, d::text d, name_key nk, prop, line::float8 line, side::text side, mult::float8 m,
 p_pub::float8 p, p_pub_strict::float8 ps, rk FROM nba_research.x2_fs_picks WHERE variant IN ('A_pub','A_pub_strict') AND rk<=30""")
    app_of = {"f": "fliff", "s": "sleeper"}
    udrows = U[(U.app == "underdog") & (U.side == "U")]
    idx = {sc: {} for sc in SCORES}
    for sc in SCORES:
        d_ = H.lg(U["s_" + sc]) - H.lg(U.p_win)
        for a, d, nk, prop, line, side, v in zip(U.app, U.d, U.nk, U["prop"], U.line, U.side, d_):
            idx[sc][(a, d, nk, prop, round(float(line), 2), side)] = float(v)

    def udv_rows(sc):
        col = udrows.p_win if sc is None else udrows["s_" + sc]
        return [[d, nk, prop, line, m, team, game if isinstance(game, str) else "", st, pw] for d, nk, prop, line, m, team, game, st, pw in
                zip(udrows.d, udrows.nk, udrows["prop"], udrows.line, udrows.m, udrows.team, udrows.game_id, udrows.st, col)]
    S8.GR.update(S8.raw_grades(H.CONN))
    S8.load("drop", H.CONN, udv_rows(None))            # fills the extract cache
    orig = {k: [list(r) for r in S8.CACHE[k]] for k in ("fs", "flfav", "anchor")}
    cover = {}

    def delta(sc, key):
        cover.setdefault("n", 0); cover.setdefault("hit", 0)
        if sc is None:
            cover["n"] += 1
            cover["hit"] += key in idx[SCORES[0]]
            return 0.0
        return idx[sc].get(key, 0.0)

    def pools_for(sc):
        anchor = []
        for r in orig["anchor"]:
            r = list(r)
            d_ = delta(sc, ("prizepicks", r[0], r[1], r[2], round(float(r[3]), 2), r[4]))
            for i in (8, 9):
                if r[i] != "":
                    r[i] = str(float(H.il(H.lg(float(r[i])) + d_)))
            anchor.append(r)
        flfav = []
        for r in orig["flfav"]:
            r = list(r)
            if r[8] != "":
                r[8] = str(float(H.il(H.lg(float(r[8])) + delta(sc, ("fliff", r[0], r[1], r[2], round(float(r[3]), 2), "U")))))
            flfav.append(r)
        score = {}
        for r in fs.itertuples():
            p = r.p if r.variant == "A_pub" else r.ps
            p = .5 if p != p else p
            d_ = delta(sc, (app_of[r.a], r.d, r.nk, r.prop, round(float(r.line), 2), r.side.strip()))
            score[(r.variant, r.a, r.d, r.nk, r.prop, round(float(r.line), 2), r.side.strip())] = float(H.il(H.lg(p) + d_)) * r.m
        rows = [list(r) for r in orig["fs"]]
        was = [r[3] for r in rows]
        grp = {}
        for r in rows:
            k = (r[0], r[1], r[2], r[4], r[5], round(float(r[6]), 2), r[7])
            grp.setdefault((r[0], r[1], r[2]), []).append((-score.get(k, 0.0), int(r[3]), r))
        for v in grp.values():
            for i, (_, _, r) in enumerate(sorted(v, key=lambda t: (t[0], t[1]))):
                r[3] = str(i + 1)
        if sc is None:
            emit("fs_control", same_rank_as_published=float(np.mean([a == r[3] for a, r in zip(was, rows)])))
        S8.CACHE["anchor"], S8.CACHE["flfav"], S8.CACHE["fs"] = anchor, flfav, rows
        pools, slate = S8.load("drop", H.CONN, udv_rows(sc))
        S8.CACHE.update({k: [list(r) for r in v] for k, v in orig.items()})
        return pools, slate

    D = S8.sets()
    base = {}
    for sc in [None] + SCORES:
        pools, slate = pools_for(sc)
        days = S7.season_days(slate)
        for name, label in SETS:
            sd = D[name]
            _, Z, _ = S8.run([(name, sd)], pools, slate, G_SET, days)
            z = Z["today"]
            S, N, W = z["S"][0], z["N"][0], z["W"][0]
            STAKE_[0] = S7.STAKE[sd.app]
            legs = {d: [(l.nk, l.prop, l.line) for l in pools[sd.pool].get(d, [])[:sd.n]] for d in days}
            if sc is None:
                base[name] = (S, N, legs)
            S0, N0, legs0 = base[name]
            for per in PERIODS + ["all"]:
                m = np.array([per == "all" or period(d) == per for d in days])
                if m.sum() == 0 or (S[:, m].sum(0) > 0).sum() < 10:
                    continue
                r = risk(S[:, m], N[:, m], None, W[:, m])
                on = (S[:, m].mean(0) > 0) & (S0[:, m].mean(0) > 0)
                diff = None
                if sc is not None and on.sum() > 5:
                    rng = np.random.default_rng(3)
                    ix = rng.integers(0, on.sum(), (2000, on.sum()))
                    a1, n1 = N[:, m].mean(0)[on], S[:, m].mean(0)[on]
                    a0, n0 = N0[:, m].mean(0)[on], S0[:, m].mean(0)[on]
                    dd = a1[ix].sum(1) / n1[ix].sum(1) - a0[ix].sum(1) / n0[ix].sum(1)
                    diff = [float(a1.sum() / n1.sum() - a0.sum() / n0.sum()), float(np.quantile(dd, .025)), float(np.quantile(dd, .975))]
                changed = np.mean([1 - len(set(legs[d]) & set(legs0[d])) / max(1, len(legs[d])) for d, k in zip(days, m) if k and legs[d]])
                emit("elected", set=label, per=per, score=sc or "p_win", droi=diff, changed=float(changed), **r)
            log("elected", sc, name)
        save()
    emit("elected_cover", share=cover.get("hit", 0) / max(1, cover.get("n", 1)))


# ------------------------------------------------------------------ main
def main():
    import psycopg
    H.CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    global CONN
    CONN = H.CONN
    CONN.execute("SET statement_timeout = '900s'")
    CONN.execute("SET max_parallel_workers_per_gather = 0")
    H._q_plain = HB._q
    H.q_close = lambda a, b: pd.DataFrame(columns=["d", "player", "mk", "line", "po", "nb"])
    H.save = lambda: None
    R, g, tl = build_rows()
    log("rows", R.shape)
    R = oracle_features(R, g, tl)
    R = walk(R)
    U = HB.build()
    log("universe", len(U), U.groupby(["app", "season"]).size().to_dict())
    t = U[U.scope].assign(v=U.p_win * U.m).sort_values(["app", "d", "v"], ascending=[True, True, False]).drop_duplicates(["app", "d", "nk"]).groupby(["app", "d"]).head(10)
    keys = {"any": set(zip(U.d, U.pid)), "top": set(zip(t.d, t.pid))}
    minute_tables(R, keys)
    save()
    U = reprice(U, R)
    U = add_scores(U)
    for name, fn in (("logloss", logloss), ("shuffle", shuffle_rank), ("top10", topn), ("elected", elected)):
        try:
            fn(U)
        except Exception:
            import traceback
            traceback.print_exc(); emit("error", part=name, why=traceback.format_exc()[-1500:])
        save()
        log("DONE", name)
    log("DONE rows", len(OUT))


if __name__ == "__main__":
    main()
