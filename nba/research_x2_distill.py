#!/usr/bin/env python3
"""
X2 DISTILL R1 - what does the posted main line know that baseline v2 (day layer) does not, and how much of it is learnable?
Research only. Reads box scores, schedule, injury reports, x2_baseline_v2*, x2_legs. Writes only nba_research.x2_distill_out / x2_distill_pred.
STAGE=dev   : reads nothing dated 2026-07-01 or later.   STAGE=test : 2026-27, run once after the choices are committed.
AL, AH, AF, AY : shift strength in percent for the own / history / full / outcome-trained corrections (frozen for test).
Every feature for date d uses only games dated before d, plus the injury report published by the stated time. No posted line enters any feature of
the "own" groups; the "own" distilled correction does use earlier lines as its TRAINING TARGET; the outcome-trained correction ("ownY") uses no line at all.
"""
import os, sys, subprocess, json, time, hashlib
if not os.environ.get("X2_NOPIP"):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "lightgbm", "numba"], check=True)
import numpy as np, pandas as pd, lightgbm as lgb
from scipy import stats as st
import x2_bv2_core as C

T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
STAGE = os.environ.get("STAGE", "dev"); CUT = pd.Timestamp("2026-07-01")
DEV_END = pd.Timestamp("2026-02-01"); NR = int(os.environ.get("NROUND", "250"))

# ------------------------------------------------------------------ props
BASE = C.BASE; CW = C.CW
PR = BASE + list(CW)                                   # 23 full-game props
MAIN = ["pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "fantasy", "fga", "fgm", "fg3a", "fg2a", "fg2m", "fta", "ftm"]
THIN = ["stl", "blk", "stocks", "tov", "pf", "oreb", "dreb"]
PIX = {p: i for i, p in enumerate(PR)}
def combo(mat):
    """columns in BASE order (last axis) -> columns in PR order"""
    return np.concatenate([mat] + [sum(mat[..., BASE.index(k)] * w for k, w in v.items())[..., None] for v in CW.values()], axis=-1)

APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff", "pick6"]


# ------------------------------------------------------------------ data
def load_all():
    c = C.conn(); c.execute("SET statement_timeout='900s'")
    raw = C.load(c)
    lo, hi = ("2024-10-01", "2026-07-01") if STAGE == "dev" else ("2024-10-01", "2027-07-01")
    cols = ", ".join(f"mean[{C.PID[p]+1}] mu_{p}, phi[{C.PID[p]+1}]/1000.0 ph_{p}" for p in PR)
    D = C.q(c, f"""SELECT game_date d, player_id pid, game_id::bigint gid, team_id::bigint tid, opp_id::bigint opp, home::int home, src, status::text status, exp_out::int exp_out,
        missed, p_play, exp_min, min_q10, min_q90, min_sd, formula_version, {cols} FROM nba_research.x2_baseline_v2_rows WHERE layer='D' AND game_date>='{lo}' AND game_date<'{hi}'""")
    maps = C.q(c, "SELECT month, prop_id, cuts::text cuts, g::text g, formula_version FROM nba_research.x2_baseline_v2_maps WHERE layer='D'")
    L = C.q(c, f"""SELECT game_date d, season, app, player_id pid, prop, line::float8 line, side, mult::float8 mult, mult_src, p_mkt::float8 p_mkt, stat_actual::float8 actual, void::int void,
        coalesce(playable,true)::int playable, spread::float8 spread, total::float8 total, snapshot_ts ts
        FROM nba_research.x2_legs WHERE line_type='regular' AND NOT coalesce(is_alt,false) AND app<>'fliff_sb' AND player_id IS NOT NULL AND game_date>='{lo}' AND game_date<'{hi}'""")
    al = C.q(c, "SELECT app_prop, prop FROM nba_research.x2_baseline_v2_alias")
    trav = C.q(c, "SELECT game_id::bigint gid, home_travel_km, away_travel_km, home_tz_change, away_tz_change, venue_alt_ft FROM nba_research.x2_signals_game")
    ref = C.q(c, "SELECT nba_player_id pid, max(age) age, max(draft_year::text) draft_year FROM nba_ref.players WHERE nba_player_id IS NOT NULL GROUP BY 1")
    rep = C.load_reports(c, lo, D.d.max()); names = C.load_names(c); c.close()
    return raw, D, maps, L, al, trav, ref, rep, names

def prepare(raw, D, L, al):
    D["d"] = pd.to_datetime(D.d); D["status"] = D.status.fillna("").astype(str).str.strip().replace("-", "")
    if STAGE == "dev":
        for k in ("h", "t", "s"): raw[k] = raw[k][raw[k].d < CUT]
    h, t, S = C.prep(raw)
    h["starter"] = h.starter.fillna(0).astype(float)
    for k, w in CW.items(): h[k] = sum(h[a] * v for a, v in w.items())
    h["use36"] = (h.fga + .44 * h.fta + h.tov) / np.maximum(h["min"], 4) * 36
    h["q4m"] = h["min_q4"] / np.maximum(h["min"], 1)
    h = h.sort_values(["pid", "d", "gid"]).reset_index(drop=True)
    D = D.drop_duplicates(["d", "pid"]).sort_values(["d", "gid", "tid", "pid"]).reset_index(drop=True)
    amap = dict(zip(al.app_prop, al.prop)); amap.update({p: p for p in PR if p not in amap})
    L["d"] = pd.to_datetime(L.d); L["prop"] = L.prop.map(amap); L = L[L.prop.isin(PR)].copy(); L["pid"] = L.pid.astype("int64")
    L["ts"] = pd.to_datetime(L.ts, utc=True, format="ISO8601")
    return h, t, D, L

def representative(L):
    """one line per player-prop-day: PrizePicks regular line; else the median of the other apps' regular lines, snapped to the quoted line nearest the
    median (ties by priority underdog, betr, sleeper, fliff, pick6)"""
    k = ["d", "pid", "prop"]
    a = L.groupby(k + ["app"], sort=False).agg(line=("line", "median"), actual=("actual", "max"), void=("void", "min"), spread=("spread", "median"), total=("total", "median"), ts=("ts", "max"), season=("season", "first")).reset_index()
    med = a.groupby(k).line.transform("median"); n = a.groupby(k).line.transform("size"); a["napps"] = n
    pri = a.app.map({x: i for i, x in enumerate(APPS)})
    a["key"] = np.where(a.app == "prizepicks", -1.0, (a.line - med).abs() * 100 + pri)
    r = a.sort_values(k + ["key"]).drop_duplicates(k).drop(columns="key")
    spread_apps = a.assign(dev=a.line - a.merge(r[k + ["line"]].rename(columns={"line": "rl"}), on=k, how="left").rl.values)
    return r.reset_index(drop=True), spread_apps


# ------------------------------------------------------------------ player-date features (independent of prop) and prop-specific history
def build_features(h, t, D, trav, ref):
    hd = C.dn(h.d); pv = h.pid.values.astype(np.int64); rd = C.dn(D.d); ix = C.lookup(pv, hd, D.pid.values.astype(np.int64), rd); no = ix < 0; J = np.maximum(ix, 0)
    g = h.groupby("pid", sort=False)
    def roll(cols, w, fn="mean"):
        r = g[cols].rolling(w, min_periods=1); r = r.mean() if fn == "mean" else r.median() if fn == "median" else r.std()
        return r.reset_index(level=0, drop=True).sort_index()
    def at(x):
        a = np.asarray(x, np.float32)[J].copy(); a[no] = np.nan; return a
    groups = {}
    F = {}
    def add(group, name, v): F[name] = np.asarray(v, np.float32); groups.setdefault(group, []).append(name)
    # ---- prop-specific windows: (rows, windows, 23)
    W = []; wn = []
    for w in (1, 3, 5, 10, 20): W.append(at(h[PR] if w == 1 else roll(PR, w))); wn.append(f"mean{w}")
    for w in (5, 10, 20): W.append(at(roll(PR, w, "median"))); wn.append(f"med{w}")
    sg = h.groupby(["pid", "season"], sort=False)[PR].expanding().mean().reset_index(level=[0, 1], drop=True).sort_index(); S_ = at(sg); same = (h.season.values[J] == D.d.map(season_of).values) & ~no; S_[~same] = np.nan; W.append(S_); wn.append("season")
    W.append(at(g[PR].ewm(halflife=2).mean().reset_index(level=0, drop=True).sort_index())); wn.append("ew2")
    W = np.stack(W, axis=1); STD10 = at(roll(PR, 10, "std"))
    # per-minute rates
    cum = {w: at(roll(PR, w)) / np.maximum(at(roll(["min"], w)), 1) for w in (3, 10, 40)}
    R = np.stack([cum[3], cum[10], cum[40]], axis=1)
    # ---- minutes
    E = D.exp_min.values.astype(float)
    mins = {w: at(h[["min"]] if w == 1 else roll(["min"], w))[:, 0] for w in (1, 2, 3, 5, 10, 20)}
    for w, v in mins.items(): add("minutes", f"min{w}_vs_exp", v - E)
    for k in (2, 3):
        add("minutes", f"min_lag{k}_vs_exp", at(g["min"].shift(k - 1)) - E)
    add("minutes", "min3_10", mins[3] - mins[10]); add("minutes", "min1_10", mins[1] - mins[10]); add("minutes", "min10_20", mins[10] - mins[20])
    mx = g["min"].rolling(10, min_periods=1).max().reset_index(level=0, drop=True).sort_index(); add("minutes", "minmax10_vs_exp", at(mx) - E)
    u3, u10, u40 = (at(roll(["use36"], w))[:, 0] for w in (3, 10, 40))
    add("minutes", "use3_40", u3 - u40); add("minutes", "use10_40", u10 - u40); add("minutes", "use10", u10)
    # ---- role / starter
    st1 = at(h[["starter"]])[:, 0]; st5 = at(roll(["starter"], 5))[:, 0]; st20 = at(roll(["starter"], 20))[:, 0]
    add("role", "st_last", st1); add("role", "st5", st5); add("role", "st20", st20); add("role", "st_change", st1 - st20); add("role", "st_change5", st5 - st20)
    chg = (h.starter != g.starter.shift(1)).astype(float); h["_chg"] = chg
    add("role", "st_flips10", at(h.groupby("pid", sort=False)["_chg"].rolling(10, min_periods=1).sum().reset_index(level=0, drop=True).sort_index()))
    # minutes in last game as starter vs bench for him (what a start is worth)
    ms = h["min"].where(h.starter > 0); mb = h["min"].where(h.starter == 0)
    for nm, s in (("min_as_starter", ms), ("min_off_bench", mb)):
        h["_x"] = s; add("role", nm + "_vs_exp", at(h.groupby("pid", sort=False)._x.ewm(halflife=5, ignore_na=True).mean().reset_index(level=0, drop=True).sort_index()) - E)
    # ---- return from absence / own status
    tgi = {k: i for i, k in enumerate(zip(t.tid.values, t.gid.values))}; hti = np.array([tgi[k] for k in zip(h.tid.values, h.gid.values)])
    gap = np.zeros(len(h)); since = np.zeros(len(h)); gsince = np.zeros(len(h)); wteam = np.zeros(len(h)); hs = h.season.values; htid = h.tid.values
    for i in range(len(h)):
        samep = i > 0 and pv[i] == pv[i - 1]
        if samep and htid[i] == htid[i - 1]: wteam[i] = wteam[i - 1] + 1
        if samep and hs[i] == hs[i - 1]:
            gp = hti[i] - hti[i - 1] - 1 if htid[i] == htid[i - 1] else 0
            if gp >= 3: gap[i] = gp; since[i] = 0
            else: gap[i] = gap[i - 1]; since[i] = since[i - 1] + 1
        else: since[i] = 60
    missed = D.missed.values.astype(float)
    add("return", "missed", missed); add("return", "since_gap", np.minimum(at(since[:, None])[:, 0], 60)); add("return", "gap_len", at(gap[:, None])[:, 0])
    add("return", "rest_own", np.where(no, np.nan, np.minimum(rd - hd[J], 60)))
    for s in "ODQPAN": add("return", "st_" + s, (D.status.values == s).astype(float))
    g10 = pd.Series(hti).groupby(pv).diff(9); add("return", "games_missed_in_last10app", at((g10 - 9).values[:, None])[:, 0])
    # ---- trade / tenure / age
    newt = np.where(no, np.nan, (h.tid.values[J] != D.tid.values).astype(float))
    add("trade_age", "newteam", newt); add("trade_age", "games_with_team", np.where(newt == 1, 0, np.minimum(at(wteam[:, None])[:, 0] + 1, 120)))
    add("trade_age", "career_n", np.where(no, 0, np.minimum(g.cumcount().values[J], 300)))
    rm = ref.set_index("pid"); age = D.pid.map(pd.to_numeric(rm.age, errors="coerce")).values.astype(float); yr = D.d.map(lambda x: x.year if x.month >= 9 else x.year - 1).values
    dy = D.pid.map(pd.to_numeric(rm.draft_year, errors="coerce")).values.astype(float)
    add("trade_age", "age", age - (2026 - yr)); add("trade_age", "exp_years", yr - dy); add("trade_age", "rookie", (yr - dy == 0).astype(float))
    # ---- schedule
    add("schedule", "home", D.home.values)
    tt = t.sort_values(["tid", "d"]); tk = tt.tid.values.astype(np.int64); td_ = C.dn(tt.d); ti = C.lookup(tk, td_, D.tid.values.astype(np.int64), rd); oi = C.lookup(tk, td_, D.opp.values.astype(np.int64), rd)
    for pre, idx in (("t", ti), ("o", oi)):
        K = np.maximum(idx, 0); add("schedule", pre + "_rest", np.where(idx >= 0, np.minimum(rd - td_[K], 15), np.nan))
        for days in (4, 7):
            lo_ = np.searchsorted(tk.astype(np.int64) * 100000 + td_, (D.tid if pre == "t" else D.opp).values.astype(np.int64) * 100000 + rd - days, side="left")
            add("schedule", f"{pre}_g{days}", np.where(idx >= 0, np.maximum(idx + 1 - lo_, 0), 0))
    tv = trav.drop_duplicates("gid").set_index("gid")
    for nm in ("travel_km", "tz_change"):
        a = D.gid.map(tv["home_" + nm]).values.astype(float); b = D.gid.map(tv["away_" + nm]).values.astype(float)
        add("schedule", nm, np.where(D.home.values == 1, a, b)); add("schedule", "opp_" + nm, np.where(D.home.values == 1, b, a))
    add("schedule", "alt", D.gid.map(tv.venue_alt_ft).values.astype(float))
    # ---- team strength / blowout / garbage time
    tt2 = tt.copy(); tt2["absm"] = tt2.pm.abs()
    for w in (10, 40):
        v = tt2.groupby("tid", sort=False).pm.rolling(w, min_periods=1).mean().reset_index(level=0, drop=True).reindex(tt2.index).values
        a = np.where(ti >= 0, v[np.maximum(ti, 0)], np.nan); b = np.where(oi >= 0, v[np.maximum(oi, 0)], np.nan)
        add("blowout", f"net{w}", a); add("blowout", f"opp_net{w}", b); add("blowout", f"edge{w}", a - b); add("blowout", f"mismatch{w}", np.abs(a - b))
    pmap = dict(zip(zip(t.tid.values, t.gid.values), t.pm.values)); hpm = np.abs(np.array([pmap[k] for k in zip(h.tid.values, h.gid.values)], float))
    for nm, mask in (("blow", hpm >= 15), ("close", hpm <= 7)):
        h["_x"] = h["min"].where(mask); v = h.groupby("pid", sort=False)._x.ewm(halflife=15, ignore_na=True).mean().reset_index(level=0, drop=True).sort_index()
        add("blowout", f"min_{nm}_vs20", at(v) - mins[20])
        h["_x"] = h.q4m.where(mask); v = h.groupby("pid", sort=False)._x.ewm(halflife=15, ignore_na=True).mean().reset_index(level=0, drop=True).sort_index(); add("blowout", f"q4share_{nm}", at(v))
    add("blowout", "q4share10", at(g.q4m.rolling(10, min_periods=1).mean().reset_index(level=0, drop=True).sort_index()))
    # ---- season phase
    add("season", "month", D.d.dt.month.values); add("season", "post", np.isin(D.gid.values // 10000000, [4, 5]).astype(float))
    tg = tt.groupby(["tid", "season"], sort=False).cumcount().values + 1; sm = (ti >= 0) & (tt.season.values[np.maximum(ti, 0)] == D.d.map(season_of).values)
    add("season", "team_game_no", np.where(sm, tg[np.maximum(ti, 0)], 0))
    add("season", "days_into", (D.d - pd.to_datetime(yr.astype(str), format="%Y") - pd.Timedelta(days=290)).dt.days.values)
    # ---- fouls
    pf36 = h.pf / np.maximum(h["min"], 4) * 36; h["_x"] = pf36
    add("foul", "pf36_20", at(h.groupby("pid", sort=False)["_x"].rolling(20, min_periods=1).mean().reset_index(level=0, drop=True).sort_index()))
    h["_x"] = (h.pf >= 5).astype(float); add("foul", "foul5_share20", at(h.groupby("pid", sort=False)._x.rolling(20, min_periods=1).mean().reset_index(level=0, drop=True).sort_index()))
    add("foul", "pf_last", at(h[["pf"]])[:, 0])
    # ---- rotation stability
    add("rotation", "min_std10", at(roll(["min"], 10, "std"))[:, 0])
    st_sets = h[h.starter > 0].groupby(["tid", "gid"]).pid.agg(set).to_dict(); ov = np.full(len(tt), np.nan); prev = {}
    for i, (tid_, gid_) in enumerate(zip(tt.tid.values, tt.gid.values)):
        s = st_sets.get((tid_, gid_))
        if s and tid_ in prev: ov[i] = len(s & prev[tid_]) / 5
        if s: prev[tid_] = s
    tt2["ov"] = ov; v = tt2.groupby("tid", sort=False).ov.rolling(10, min_periods=1).mean().reset_index(level=0, drop=True).reindex(tt2.index).values
    add("rotation", "team_lineup_stability", np.where(ti >= 0, v[np.maximum(ti, 0)], np.nan))
    h["_x"] = (h["min"] >= 10).astype(float); n10 = h.groupby(["tid", "gid"])._x.sum(); tt2["n10"] = [n10.get(k, np.nan) for k in zip(tt2.tid.values, tt2.gid.values)]
    v = tt2.groupby("tid", sort=False).n10.rolling(10, min_periods=1).mean().reset_index(level=0, drop=True).reindex(tt2.index).values
    add("rotation", "team_depth10", np.where(ti >= 0, v[np.maximum(ti, 0)], np.nan))
    log("player features")
    return F, groups, W, wn, R, STD10, mins, u10, at(roll(["fga", "ast", "reb", "fta", "pts"], 10))

def season_of(x): y = x.year if x.month >= 9 else x.year - 1; return f"{y}-{str(y+1)[2:]}"

def teammate_features(D, mins, u10, vol, F, groups):
    """teammates expected out at the cut-off (baseline day rows), weighted by how new the absence is"""
    def add(group, name, v): F[name] = np.asarray(v, np.float32); groups.setdefault(group, []).append(name)
    m10 = np.nan_to_num(mins[10]); ms = np.nan_to_num(D.missed.values.astype(float)); out = D.exp_out.values.astype(float)
    pos = D.pos.values; code = pd.factorize(D.gid.astype(str) + "_" + D.tid.astype(str))[0]; n = code.max() + 1
    def tot(x, by=None):
        k = code if by is None else code * 4 + by; return np.bincount(k, x, n * (1 if by is None else 4))[k] - x
    fresh = np.clip(1 - ms / 15, 0, 1); w = out * (m10 >= 10); vm = np.nan_to_num(vol) * (w * fresh)[:, None]
    add("teammates", "out_min", tot(m10 * w * fresh)); add("teammates", "out_min_same", tot(m10 * w * fresh, pos))
    add("teammates", "out_min_new", tot(m10 * w * (ms == 0))); add("teammates", "out_min_new_same", tot(m10 * w * (ms == 0), pos))
    add("teammates", "out_min_old", tot(m10 * w * (ms >= 1) * fresh)); add("teammates", "out_n", tot(w))
    for j, k in enumerate(("fga", "ast", "reb", "fta", "pts")): add("teammates", "out_" + k, tot(vm[:, j]))
    add("teammates", "out_use", tot(np.nan_to_num(u10) * m10 / 36 * w * fresh))
    ret = (1 - out) * (ms >= 1) * (ms < 15) * (m10 >= 10); add("teammates", "ret_min", tot(m10 * ret)); add("teammates", "ret_min_same", tot(m10 * ret, pos))
    q = (D.status.values == "Q") * (m10 >= 10) * 1.; add("teammates", "q_min", tot(m10 * q)); add("teammates", "q_min_same", tot(m10 * q, pos))
    act = (1 - out) * np.nan_to_num(D.exp_min.values.astype(float)); add("teammates", "active_expmin", tot(act) + act)
    z = pd.DataFrame({"c": code, "v": act}); add("teammates", "rank_expmin", z.groupby("c").v.rank(ascending=False, method="first").values)
    # opponent's absences
    om = pd.DataFrame({"gid": D.gid.values, "tid": D.tid.values, "m": m10 * w * fresh}).groupby(["gid", "tid"]).m.sum()
    add("opponent", "opp_out_min", np.array([om.get(k, 0.) for k in zip(D.gid.values, D.opp.values)]))

def onoff_features(h, D, F, groups):
    """per player: games without vs with each teammate who is expected out tonight, from earlier games of the same team only"""
    V = h[["min"] + BASE].fillna(0).values.astype(float); nv = V.shape[1]
    games = h.groupby(["tid", "d", "gid"], sort=True).indices; pid = h.pid.values; mn = h["min"].values
    out = {}
    for r, (g_, tid, p, o) in enumerate(zip(D.gid.values, D.tid.values, D.pid.values, D.exp_out.values)):
        if o: out.setdefault((tid, g_), []).append(p)
    rows_by = {}
    for r, (tid, g_) in enumerate(zip(D.tid.values, D.gid.values)): rows_by.setdefault((tid, g_), []).append(r)
    res = np.full((len(D), nv), np.nan); wt = np.zeros(len(D)); nx = np.zeros(len(D)); dp = D.pid.values
    state = {}
    order = sorted(games.keys())
    last_season = {}
    for (tid, d, gid) in order:
        ii = games[(tid, d, gid)]
        s = state.setdefault(tid, {"n": 0, "seen": {}, "mm": {}, "w": {}, "wo": {}})
        season = season_of(pd.Timestamp(d))
        if last_season.get(tid) != season:
            for dct in (s["w"], s["wo"]):
                for k in dct: dct[k] = dct[k] * .5
            last_season[tid] = season
        key = (tid, gid)
        if key in out and key in rows_by:
            for r in rows_by[key]:
                p = dp[r]; acc = np.zeros(nv); tw = 0.; cnt = 0
                for x in out[key]:
                    if x == p or s["mm"].get(x, 0) < 12: continue
                    a = s["w"].get((p, x)); b = s["wo"].get((p, x))
                    if a is None or b is None or a[0] < 1 or b[0] < 1: continue
                    k = b[0] / (b[0] + 4) * min(1., s["mm"][x] / 30)
                    acc += (b[1:] / b[0] - a[1:] / a[0]) * k; tw += k; cnt += 1
                res[r] = acc if cnt else 0.; wt[r] = tw; nx[r] = cnt
        present = {pid[i]: i for i in ii}
        members = {x for x, last in s["seen"].items() if s["n"] - last <= 41} | set(present)
        for p, i in present.items():
            v = np.empty(nv + 1); v[0] = 1; v[1:] = V[i]
            for x in members:
                if x == p or s["mm"].get(x, 0) < 12: continue
                dct = s["w"] if x in present else s["wo"]; k = (p, x); old = dct.get(k)
                dct[k] = v.copy() if old is None else old + v
        for p, i in present.items():
            s["seen"][p] = s["n"]; s["mm"][p] = mn[i] if p not in s["mm"] else .8 * s["mm"][p] + .2 * mn[i]
        s["n"] += 1
    def add(name, v): F[name] = np.asarray(v, np.float32); groups.setdefault("onoff", []).append(name)
    res = np.where(np.isnan(res), 0, res)
    add("onoff_min", res[:, 0]); add("onoff_weight", wt); add("onoff_n", nx)
    log("on/off")
    return combo(res[:, 1:])            # (rows, 23)

def dvp(h, D):
    """opponent allowed per game to the position over its last 15 games, relative to the league at the same date; and overall"""
    stats = PR; rd = C.dn(D.d); out = []
    pc = h.posg.map({"G": 1, "F": 2, "C": 3}).fillna(2).astype(int)
    for bypos in (True, False):
        k = pc if bypos else pc * 0
        a = h.assign(pc=k).groupby(["opp", "pc", "d"], sort=True)[stats].sum().reset_index()
        a["ent"] = a.opp.astype(np.int64) * 10 + a.pc
        v = a.groupby("ent", sort=False)[stats].rolling(15, min_periods=3).mean().reset_index(level=0, drop=True).sort_index().values
        lg = a.groupby(["pc", "d"])[stats].mean(); lgv = lg.groupby(level=0).rolling(60, min_periods=1).mean(); lgv = lgv.reset_index(level=0, drop=True).sort_index()
        lk = lgv.index.get_level_values(0).values.astype(np.int64); ld = C.dn(lgv.index.get_level_values(1))
        dk = (D.pos.values if bypos else D.pos.values * 0).astype(np.int64)
        i = C.lookup(a.ent.values.astype(np.int64), C.dn(a.d), D.opp.values.astype(np.int64) * 10 + dk, rd); j = C.lookup(lk, ld, dk, rd)
        x = v[np.maximum(i, 0)] / np.maximum(lgv.values[np.maximum(j, 0)], .05) - 1; x[(i < 0) | (j < 0)] = np.nan; out.append(x.astype(np.float32))
    return out

def opp_pace(t, D, F, groups):
    tt = t.sort_values(["tid", "d"]); tk = tt.tid.values.astype(np.int64); td_ = C.dn(tt.d); rd = C.dn(D.d)
    v = tt.groupby("tid", sort=False).poss.rolling(15, min_periods=1).mean().reset_index(level=0, drop=True).reindex(tt.index).values
    for nm, col in (("pace_t", D.tid), ("pace_o", D.opp)):
        i = C.lookup(tk, td_, col.values.astype(np.int64), rd); F[nm] = np.where(i >= 0, v[np.maximum(i, 0)], np.nan).astype(np.float32); groups.setdefault("opponent", []).append(nm)

def late_features(raw, D, rep, names, L, mins, u10, F, groups):
    """injury news after the baseline cut-off: (c1) as of the time the board was captured, (c2) as of five minutes before the first tip"""
    cap = L[L.app == "prizepicks"].groupby("d").ts.median().to_dict(); other = L.groupby("d").ts.median().to_dict()
    for k, v in other.items(): cap.setdefault(k, v)
    z = raw["s"][["gid", "d", "tip"]]; tt = raw["t"][["gid", "d"]].drop_duplicates("gid"); z = pd.concat([z, tt[~tt.gid.isin(set(z.gid))].merge(raw["sg"], on="gid", how="left")]); z["tip"] = pd.to_datetime(z.tip, utc=True, format="ISO8601")
    pre = {d: (v - pd.Timedelta(minutes=5)) for d, v in z.groupby("d").tip.min().items() if pd.notna(v)}
    rows = D[["d", "tid", "pid", "gid"]]
    m10 = np.nan_to_num(mins[10]); code = pd.factorize(D.gid.astype(str) + "_" + D.tid.astype(str))[0]; n = code.max() + 1
    out0 = D.exp_out.values.astype(bool); pos = D.pos.values
    for tag, cuts in (("cap", cap), ("tip", pre)):
        stl = C.statuses(rows, C.listings(rep, cuts, names))     # core v2.2 interface; "X" = listed by another team that day
        known = stl != "N"; outl = np.isin(stl, ["O", "D", "X"])
        new = known & outl & ~out0; clr = known & out0 & ~outl & np.isin(D.status.values, ["O", "D", "Q"])
        delta = m10 * (m10 >= 10) * (new.astype(float) - clr.astype(float))
        def tot(x, by=None):
            k = code if by is None else code * 4 + by; return np.bincount(k, x, n * (1 if by is None else 4))[k] - x
        def add(name, v): F[name] = np.asarray(v, np.float32); groups.setdefault("m_late_" + tag, []).append(name)
        add(f"{tag}_dmin", tot(delta)); add(f"{tag}_dmin_same", tot(delta, pos)); add(f"{tag}_duse", tot(np.nan_to_num(u10) * delta / 36))
        add(f"{tag}_own_out", new.astype(float)); add(f"{tag}_own_clear", clr.astype(float))
        for s in "QPA": add(f"{tag}_own_{s}", (stl == s).astype(float))
        add(f"{tag}_own_changed", (known & (stl != D.status.values)).astype(float))
        om = pd.DataFrame({"gid": D.gid.values, "tid": D.tid.values, "m": delta}).groupby(["gid", "tid"]).m.sum()
        add(f"{tag}_opp_dmin", np.array([om.get(k, 0.) for k in zip(D.gid.values, D.opp.values)]))
    log("late injury features")


# ------------------------------------------------------------------ distribution helpers
def load_maps(maps, version):
    M = {}
    maps = maps[maps.formula_version == version]
    for m, pid_, cuts, g in zip(maps.month.astype(str).str[:7], maps.prop_id, maps.cuts, maps.g):
        cu = np.array(json.loads(cuts.replace("{", "[").replace("}", "]")), float); G = np.array(json.loads(g.replace("{", "[").replace("}", "]")), float).reshape(-1, 51)
        M[(m, int(pid_))] = (cu, G)
    return M

def calrows(M, prop, month, mu):
    """prop: scalar name; month: array of 'YYYY-MM'"""
    G = np.tile(C.UG, (len(mu), 1)); b32 = C.f32(mu)
    for m in np.unique(month):
        z = M.get((m, C.PID[prop]))
        if z is None: continue
        s = np.where(month == m)[0]; G[s] = z[1][C.binof(b32[s], z[0])]
    return G

def med_of(prop, mu, phi, G):
    mu = np.maximum(mu, .003); i = np.clip((G < .5).sum(1), 1, 50); r = np.arange(len(mu)); a, b = G[r, i - 1], G[r, i]
    u = C.UG[i - 1] + (.5 - a) / np.maximum(b - a, 1e-9) * (C.UG[i] - C.UG[i - 1]); u = np.clip(u, 1e-4, 1 - 1e-4)
    if C.DIST[prop] == "gamma": return st.gamma.ppf(u, mu / phi, scale=phi)
    ph = np.maximum(phi, 1.02); k = st.nbinom.ppf(u, mu / (ph - 1), 1 / ph)
    lo = C.gmap(C.cdf("nb", mu, phi, k - 1), G); hi = C.gmap(C.cdf("nb", mu, phi, k), G)
    return k - .5 + np.clip((.5 - lo) / np.maximum(hi - lo, 1e-9), 0, 1)

def crps(prop, mu, phi, G, y):
    out = np.empty(len(mu)); gam = C.DIST[prop] == "gamma"
    K = int(min(max(np.max(y), np.quantile(mu + 6 * np.sqrt(mu * np.maximum(phi, 1)), .999)) + 2, 140))
    grid = np.arange(K, dtype=float) + (.5 if gam else 0)
    for a in range(0, len(mu), 4000):
        s = slice(a, a + 4000); m = np.maximum(mu[s], .003)[:, None]; p = phi[s][:, None]
        if gam: u = st.gamma.cdf(grid[None, :], m / p, scale=p)
        else: p = np.maximum(p, 1.02); u = st.nbinom.cdf(grid[None, :], m / (p - 1), 1 / p)
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(m))[:, None]; g = G[s]
        F_ = g[r, i] * (1 - f) + g[r, i + 1] * f
        out[s] = ((F_ - (y[s][:, None] <= grid[None, :])) ** 2).sum(1)
    return out

def auc(p, y):
    n1 = y.sum(); n0 = len(y) - n1
    if not n1 or not n0: return np.nan
    r = st.rankdata(p); return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


# ------------------------------------------------------------------ model matrix
class Data:
    pass

def matrix(X, rows_p, rows_k, prop_k, groups_on):
    """rows_p: player-date index; prop_k: prop index per row; rows_k: representative-row index (for line history; -1 if none)"""
    cols = []; names = []; grp = []
    def put(g, n, v): cols.append(np.asarray(v, np.float32)); names.append(n); grp.append(g)
    p = rows_p; k = prop_k
    med = X.MED[p, k]; sd = X.SD[p, k]
    if "level" in groups_on:
        put("level", "prop", k); put("level", "med", med); put("level", "mean", X.MU[p, k]); put("level", "sd", sd); put("level", "skew_mean_med", (X.MU[p, k] - med) / sd); put("level", "phi", X.PH[p, k])
        for nm in ("exp_min", "min_q10", "min_q90", "min_sd", "p_play", "exp_out"): put("level", nm, X.D[nm].values[p])
        put("level", "exp_min_hi", X.D.min_q90.values[p] - X.D.exp_min.values[p])
    if "form" in groups_on:
        for j, w in enumerate(X.wn): put("form", "stat_" + w, (X.W[p, j, k] - med) / sd)
        put("form", "stat_std10", X.STD10[p, k] / sd)
        em = X.D.exp_min.values[p]
        for j, w in enumerate(("rate3", "rate10", "rate40")): put("form", w + "_x_expmin", (X.R[p, j, k] * em - med) / sd)
    if "onoff" in groups_on:
        put("onoff", "onoff_stat", X.ONOFF[p, k] / sd)
    if "opponent" in groups_on:
        put("opponent", "dvp_pos", X.DVP[0][p, k]); put("opponent", "dvp_all", X.DVP[1][p, k])
    for g, ns in X.groups.items():
        if g in groups_on:
            for n in ns: put(g, n, X.F[n][p])
    if "m_game" in groups_on:
        for nm in ("spread", "total", "abs_spread", "team_total"): put("m_game", nm, X.GAME[nm][p])
    if "m_hist" in groups_on:
        for nm in X.HCOLS:
            v = np.where(rows_k >= 0, X.H[nm][np.maximum(rows_k, 0)], np.nan); put("m_hist", nm, v)
    return np.column_stack(cols), names, grp

OWN = ["level", "form", "minutes", "role", "return", "teammates", "onoff", "trade_age", "opponent", "schedule", "blowout", "season", "foul", "rotation"]
LATE = ["m_late_cap", "m_late_tip"]

def history_features(X, R):
    """from earlier dates only: previous lines of the same player-prop, previous gaps (same prop, and the player's main props), previous results"""
    z = R[["d", "pid", "prop", "line", "med", "sd", "actual", "void"]].copy(); z["gs"] = (z.line - z.med) / z.sd
    z["over"] = np.where(z.actual.notna() & (z.actual != z.line), (z.actual > z.line).astype(float), np.nan); z["res"] = (z.actual - z.line) / z.sd
    z["dn"] = C.dn(z.d); z = z.sort_values(["pid", "prop", "d"]); g = z.groupby(["pid", "prop"], sort=False)
    H = pd.DataFrame(index=z.index)
    prev = g.line.shift(1); H["h_last_line"] = (prev - z.med) / z.sd; H["h_last_line_units"] = prev - g["med"].shift(1)
    H["h_last_gap"] = g.gs.shift(1); H["h_days"] = np.minimum(z.dn - g.dn.shift(1), 60); H["h_n"] = np.minimum(g.cumcount(), 100)
    H["h_line_vs_med_prev"] = prev - z.med - (g.gs.shift(1) * z.sd)
    for k in (2, 3):
        H[f"h_line_lag{k}"] = (g.line.shift(k) - z.med) / z.sd
    for w in (3, 5, 10):
        r = g.line.rolling(w, min_periods=1).mean().reset_index(level=[0, 1], drop=True).reindex(z.index)
        H[f"h_line{w}"] = (r.groupby([z.pid, z.prop]).shift(1) - z.med) / z.sd
    for hl in (2, 10):
        e = g.gs.ewm(halflife=hl).mean().reset_index(level=[0, 1], drop=True).reindex(z.index); H[f"h_gap_ew{hl}"] = e.groupby([z.pid, z.prop]).shift(1)
    H["h_prev_res"] = g.res.shift(1); H["h_prev_over"] = g.over.shift(1)
    for nm, col, w in (("h_over10", "over", 10), ("h_res10", "res", 10)):
        r = g[col].rolling(w, min_periods=1).mean().reset_index(level=[0, 1], drop=True).reindex(z.index); H[nm] = r.groupby([z.pid, z.prop]).shift(1)
    # player level: mean gap across his main props on earlier days; same-day information is excluded by looking up strictly earlier dates
    m = z[z.prop.isin(MAIN)].groupby(["pid", "d"], sort=True).gs.mean().reset_index()
    gm = m.groupby("pid", sort=False).gs
    ix = C.lookup(m.pid.values.astype(np.int64), C.dn(m.d), z.pid.values.astype(np.int64), z.dn.values)
    mm = m.gs.values; ee = gm.ewm(halflife=3).mean().reset_index(level=0, drop=True).sort_index().values
    H["h_player_gap_last"] = np.where(ix >= 0, mm[np.maximum(ix, 0)], np.nan); H["h_player_gap_ew"] = np.where(ix >= 0, ee[np.maximum(ix, 0)], np.nan)
    H = H.sort_index()
    X.HCOLS = list(H.columns); X.H = {c: H[c].values.astype(np.float32) for c in H.columns}


# ------------------------------------------------------------------ walk-forward
def folds(dates, start, every):
    """(test_mask, train_mask); every = months per block"""
    d = pd.to_datetime(dates); m = (d.dt.year * 12 + d.dt.month - 1).values; uniq = sorted(set(m[(d >= start).values])); out = []
    i = 0
    while i < len(uniq):
        blk = uniq[i:i + every]; te = np.isin(m, blk); tr = m < blk[0]; out.append((te, tr)); i += every
    return out

def fit_lgb(A, y, rounds, leaves=31, seed=7):
    p = dict(objective="huber", alpha=1.5, verbosity=-1, num_leaves=leaves, learning_rate=.05, min_data_in_leaf=300, feature_fraction=.7, bagging_fraction=.8, bagging_freq=1, lambda_l2=5., seed=seed,
             num_threads=os.cpu_count(), force_col_wise=True, max_bin=127)
    return lgb.train(p, lgb.Dataset(A, y, free_raw_data=True), rounds)

def fit_l2(A, y, rounds):
    p = dict(objective="regression", verbosity=-1, num_leaves=31, learning_rate=.04, min_data_in_leaf=1000, feature_fraction=.7, bagging_fraction=.8, bagging_freq=1, lambda_l2=10., seed=7, num_threads=os.cpu_count(), force_col_wise=True, max_bin=127)
    return lgb.train(p, lgb.Dataset(A, y, free_raw_data=True), rounds)

def run_wf(X, R, groups_on, fl, rounds, sub=None, contrib=False):
    """predict gap in sd units for representative rows"""
    A, names, grp = matrix(X, R.p.values, R.k.values, R.pk.values, groups_on)
    y = R.gap_sd.values.astype(float); pred_ = np.full(len(R), np.nan); shap = np.zeros(len(names)); ns = 0; rng = np.random.default_rng(0)
    for te, tr in fl:
        idx = np.where(tr & R.fit_ok.values)[0]
        if len(idx) < 5000 or not te.any(): continue
        if sub and len(idx) > sub: idx = np.sort(rng.choice(idx, sub, replace=False))
        b = fit_lgb(A[idx], np.clip(y[idx], -4, 4), rounds); pred_[te] = b.predict(A[te])
        if contrib:
            j = np.where(te & R.is_main.values)[0]
            if len(j):
                j = rng.choice(j, min(1500, len(j)), replace=False); sv = b.predict(A[j], pred_contrib=True); shap += np.abs(sv[:, :-1]).sum(0); ns += len(j)
    return pred_, (names, grp, shap / max(ns, 1)) if contrib else None


# ------------------------------------------------------------------ main
def main():
    raw, D, maps, L, al, trav, ref, rep, names = load_all(); log("loaded", len(D), "baseline rows", len(L), "legs", len(rep), "report rows")
    h, t, D, L = prepare(raw, D, L, al)
    version = D.formula_version.mode()[0]
    D["pos"] = D.pid.map(dict(zip(h.pid, h.posg.map({"G": 1, "F": 2, "C": 3}).fillna(2)))).fillna(2).astype(int)
    M = load_maps(maps, version)
    X = Data(); X.D = D
    X.F, X.groups, X.W, X.wn, X.R, X.STD10, mins, u10, vol = build_features(h, t, D, trav, ref)
    teammate_features(D, mins, u10, vol, X.F, X.groups)
    X.ONOFF = onoff_features(h, D, X.F, X.groups)
    X.DVP = dvp(h, D); opp_pace(t, D, X.F, X.groups); log("opponent")
    late_features(raw, D, rep, names, L, mins, u10, X.F, X.groups)
    # baseline numbers per prop
    n = len(D); X.MU = np.stack([D["mu_" + p].values for p in PR], 1).astype(np.float32); X.PH = np.stack([D["ph_" + p].values for p in PR], 1).astype(np.float32)
    mon = D.d.dt.strftime("%Y-%m").values; X.MED = np.zeros((n, len(PR)), np.float32)
    for j, p in enumerate(PR):
        mu = X.MU[:, j].astype(float); ph = X.PH[:, j].astype(float); X.MED[:, j] = med_of(p, mu, ph, calrows(M, p, mon, mu))
    X.SD = np.sqrt(np.maximum(X.MU * np.maximum(X.PH, 1.02), .09)).astype(np.float32)
    jf = PIX["fantasy"]; X.SD[:, jf] = np.sqrt(np.maximum(X.MU[:, jf] * X.PH[:, jf], 1.0))
    log("baseline medians")
    # representative lines
    R, apps_dev = representative(L)
    pix = pd.Series(np.arange(n), index=pd.MultiIndex.from_arrays([D.d, D.pid]))
    R["p"] = pix.reindex(pd.MultiIndex.from_arrays([R.d, R.pid])).values
    n0 = len(R); R = R[R.p.notna()].copy(); R["p"] = R.p.astype(int); n1 = len(R); R = R[D.src.values[R.p] != 3].sort_values(["d", "pid", "prop"]).reset_index(drop=True)
    R["pk"] = R.prop.map(PIX).astype(int); R["k"] = np.arange(len(R))
    R["med"] = X.MED[R.p, R.pk].astype(float); R["mu"] = X.MU[R.p, R.pk].astype(float); R["phi"] = X.PH[R.p, R.pk].astype(float); R["sd"] = X.SD[R.p, R.pk].astype(float)
    R["gap"] = R.line - R["med"]; R["gap_sd"] = R.gap / R["sd"]; R["is_main"] = R.prop.isin(MAIN)
    R["fit_ok"] = (D.exp_out.values[R.p] == 0) & (R.gap_sd.abs() < 8)
    R["split"] = np.where(R.season == "2026-27", "2026-27", np.where(R.season == "2024-25", "2024-25", np.where(R.d < DEV_END, "2025-26 dev", "2025-26 val")))
    # game lines (team-signed spread and total as stored with the board)
    gm = L.groupby(["d", "pid"])[["spread", "total"]].median()
    gl = gm.reindex(pd.MultiIndex.from_arrays([D.d, D.pid]))
    sp = gl.spread.values.astype(float); tot = gl.total.values.astype(float)
    tm = pd.DataFrame({"g": D.gid, "t": D.tid, "s": sp, "o": tot}).groupby(["g", "t"])[["s", "o"]].transform("median")
    sp = tm.s.values; tot = tm.o.values
    X.GAME = dict(spread=sp.astype(np.float32), total=tot.astype(np.float32), abs_spread=np.abs(sp).astype(np.float32), team_total=(tot / 2 - sp / 2).astype(np.float32))
    history_features(X, R)
    log("representative rows", n0, "with baseline", n1, "as-of", len(R))

    OUT = []
    def emit(section, rows):
        for r in rows: OUT.append((section, {k: (None if isinstance(v, float) and not np.isfinite(v) else (round(float(v), 5) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, np.integer) else v)) for k, v in r.items()}))
    emit("meta", [dict(stage=STAGE, version=version, n_base=len(D), n_rep_all=n0, n_rep_base=n1, n_rep_asof=len(R), legs=len(L), al=os.environ.get("AL"), ah=os.environ.get("AH"), af=os.environ.get("AF"), ay=os.environ.get("AY"))])
    cap = L[L.app == "prizepicks"].groupby(["season", "d"]).ts.median().reset_index(); cap["et"] = cap.ts.dt.tz_convert("America/New_York").dt.hour + cap.ts.dt.tz_convert("America/New_York").dt.minute / 60
    emit("capture", [dict(season=s, days=len(g), et_p10=g.et.quantile(.1), et_med=g.et.median(), et_p90=g.et.quantile(.9)) for s, g in cap.groupby("season")])

    sel_season = ["2026-27"] if STAGE == "test" else ["2024-25", "2025-26 dev", "2025-26 val"]
    # ---- 1. gap distribution
    Rg = R[R.split.isin(sel_season)].copy()
    em = D.exp_min.values[Rg.p]; Rg["min_bucket"] = pd.cut(em, [-1, 16, 24, 30, 99], labels=["<16", "16-24", "24-30", "30+"]).astype(str)
    s5 = X.F["st5"][Rg.p]; Rg["role"] = np.where(s5 >= .8, "starter", np.where(s5 <= .2, "bench", "mixed"))
    def dist(g): return dict(n=len(g), mean_gap=g.gap.mean(), med_gap=g.gap.median(), sd_gap=g.gap.std(), mean_abs=g.gap.abs().mean(), mean_gap_sd=g.gap_sd.mean(), rms_gap_sd=np.sqrt((g.gap_sd ** 2).mean()), share_gt_half_sd=(g.gap_sd.abs() > .5).mean(), share_line_above=(g.gap > 0).mean())
    for dim in ("prop", "min_bucket", "role"):
        for (sp_, v), g in Rg.groupby(["split", dim]): emit("gapdist_" + dim, [dict(split=sp_, key=v, **dist(g))])
    for (sp_, v), g in Rg.groupby(["split", "is_main"]): emit("gapdist_group", [dict(split=sp_, key="main" if v else "thin", **dist(g))])
    # cross-app disagreement: the floor that no model of "the line" can get under
    q = apps_dev.merge(R[["d", "pid", "prop", "sd", "gap"]], on=["d", "pid", "prop"]); q = q[(q.napps > 1)]
    for p, g in q.groupby("prop"): emit("appnoise", [dict(prop=p, n=len(g), rms_app_dev=np.sqrt((g["dev"] ** 2).mean()), rms_app_dev_sd=np.sqrt(((g["dev"] / g["sd"]) ** 2).mean()), share_same=(g["dev"] == 0).mean())])

    # ---- 2/3. decomposition
    start = pd.Timestamp("2024-12-01") if STAGE == "dev" else pd.Timestamp("2026-10-01")
    fm = folds(R.d, start, 1)
    ev = R.split.isin(sel_season).values & (R.d >= start).values & R.fit_ok.values
    def r2(pred_, mask):
        g = R[mask]; e = g.gap_sd.values - pred_[mask]; base = g.gap_sd - g.groupby("prop").gap_sd.transform("mean")
        return dict(n=int(mask.sum()), r2=1 - np.sum(e ** 2) / np.sum(base ** 2), share_ms=1 - np.sum(e ** 2) / np.sum(g.gap_sd ** 2), resid_rms_sd=np.sqrt(np.mean(e ** 2)))
    PRED = {}
    # main models, monthly refits
    specs = {"own": OWN, "hist": OWN + ["m_hist"], "full": OWN + ["m_hist", "m_game"] + LATE}
    SHAP = {}
    for nm, gs in specs.items():
        PRED[nm], SHAP[nm] = run_wf(X, R, gs, fm, NR, contrib=True); log("model", nm)
        for sp_ in sel_season:
            for isn, lab in ((True, "main"), (False, "thin")):
                m_ = ev & (R.split == sp_).values & (R.is_main == isn).values & np.isfinite(PRED[nm])
                if m_.sum() > 100: emit("r2_models", [dict(model=nm, split=sp_, group=lab, **r2(PRED[nm], m_))])
            for p in PR:
                m_ = ev & (R.split == sp_).values & (R.prop == p).values & np.isfinite(PRED[nm])
                if m_.sum() > 300: emit("r2_prop", [dict(model=nm, split=sp_, prop=p, **r2(PRED[nm], m_))])
    for nm, (names_, grp, sh) in SHAP.items():
        a = pd.DataFrame(dict(f=names_, g=grp, s=sh))
        emit("shap_group", [dict(model=nm, group=g, mean_abs_shap=v, share=v / a.s.sum()) for g, v in a.groupby("g").s.sum().sort_values(ascending=False).items()])
        emit("shap_top", [dict(model=nm, feature=r.f, group=r.g, mean_abs_shap=r.s) for r in a.sort_values("s", ascending=False).head(30).itertuples()])
    if STAGE == "dev" or os.environ.get("ABL") == "1":
        Ra = R[R.is_main].reset_index(drop=True)
        fa = folds(Ra.d, start, 4) if STAGE == "dev" else folds(Ra.d, start, 1)
        eva = Ra.split.isin(sel_season).values & (Ra.d >= start).values & Ra.fit_ok.values
        def abl(gs, tag, kind):
            pr, _ = run_wf(X, Ra, gs, fa, 120, sub=100000)
            for sp_ in sel_season + ["all"]:
                m_ = eva & np.isfinite(pr) & ((Ra.split == sp_).values if sp_ != "all" else True)
                if m_.sum() < 100: continue
                g = Ra[m_]; e = g.gap_sd.values - pr[m_]; base = g.gap_sd - g.groupby("prop").gap_sd.transform("mean")
                emit("ablation", [dict(kind=kind, tag=tag, split=sp_, n=int(m_.sum()), r2=1 - np.sum(e ** 2) / np.sum(base ** 2), share_ms=1 - np.sum(e ** 2) / np.sum(g.gap_sd ** 2))])
            log("ablation", kind, tag)
        order = OWN
        for i in range(len(order)): abl(order[:i + 1], order[i], "cumulative")
        for tag, extra in (("+spread_total", ["m_game"]), ("+line_history", ["m_hist"]), ("+late_at_capture", ["m_late_cap"]), ("+late_before_tip", LATE)): abl(OWN + extra, tag, "own_plus_one")
        abl(OWN + ["m_game"], "a spread_total", "market_steps"); abl(OWN + ["m_game", "m_hist"], "b +line_history", "market_steps"); abl(OWN + ["m_game", "m_hist"] + LATE, "c +late_injury", "market_steps")
        for gname in OWN[1:]: abl([x for x in OWN if x != gname], gname, "own_drop_one")
        for gname in OWN[1:]: abl(["level", gname], gname, "level_plus_group")
        abl(["level", "m_hist"], "line_history", "level_plus_group"); abl(["level", "m_game"], "spread_total", "level_plus_group")

    # ---- outcome-trained correction on the SAME own-data features: every played player-game, no line anywhere
    act = h.drop_duplicates(["pid", "gid"]).set_index(["pid", "gid"])[PR]
    Y = act.reindex(pd.MultiIndex.from_arrays([D.pid, D.gid])).values.astype(np.float32)
    okp = np.where((D.src.values != 3) & np.isfinite(Y[:, 0]) & (D.exp_min.values >= 8) & (D.exp_out.values == 0))[0]
    rng = np.random.default_rng(3)
    tp = np.repeat(okp, len(PR)); tk = np.tile(np.arange(len(PR)), len(okp))
    keep = rng.random(len(tp)) < min(1., 650000 / len(tp)); tp, tk = tp[keep], tk[keep]
    A, ynames, ygrp = matrix(X, tp, np.full(len(tp), -1), tk, OWN)
    z = np.clip((Y[tp, tk] - X.MU[tp, tk]) / X.SD[tp, tk], -4, 4); td_ = D.d.iloc[tp].reset_index(drop=True)
    B, _, _ = matrix(X, R.p.values, R.k.values, R.pk.values, OWN)
    zhat = np.full(len(R), np.nan); shy = np.zeros(len(ynames)); ns = 0
    mm = (R.d.dt.year * 12 + R.d.dt.month - 1).values; tm_ = (td_.dt.year * 12 + td_.dt.month - 1).values
    for mv in sorted(set(mm[(R.d >= start).values])):
        idx = np.where(tm_ < mv)[0]
        if len(idx) < 20000: continue
        if len(idx) > 300000: idx = np.sort(rng.choice(idx, 300000, replace=False))
        b = fit_l2(A[idx], z[idx], 150); s = mm == mv; zhat[s] = b.predict(B[s])
        j = rng.choice(np.where(s)[0], min(1000, s.sum()), replace=False); shy += np.abs(b.predict(B[j], pred_contrib=True)[:, :-1]).sum(0); ns += len(j)
    a = pd.DataFrame(dict(f=ynames, g=ygrp, s=shy / max(ns, 1)))
    emit("shap_group", [dict(model="ownY", group=g, mean_abs_shap=v, share=v / a.s.sum()) for g, v in a.groupby("g").s.sum().sort_values(ascending=False).items()])
    emit("shap_top", [dict(model="ownY", feature=r.f, group=r.g, mean_abs_shap=r.s) for r in a.sort_values("s", ascending=False).head(30).itertuples()])
    del A, B; log("outcome-trained model")
    for sp_ in sel_season:
        for isn, lab in ((True, "main"), (False, "thin")):
            m_ = ev & (R.split == sp_).values & (R.is_main == isn).values & np.isfinite(zhat)
            if m_.sum() > 100: emit("r2_models", [dict(model="ownY_no_line_target", split=sp_, group=lab, **r2(zhat, m_))])

    # ---- 4. box-score accuracy
    R["actual_ok"] = R.actual.notna() & (R["void"].fillna(0) == 0)
    month = R.d.dt.strftime("%Y-%m").values
    delta = {nm: PRED[nm] * R["sd"].values for nm in specs}; delta["ownY"] = zhat * R["sd"].values; delta["line"] = R.gap.values.copy()
    have = np.isfinite(delta["own"]) & np.isfinite(delta["ownY"]) & np.isfinite(delta["hist"]) & np.isfinite(delta["full"])
    ES = have & R.actual_ok.values & R.split.isin(sel_season).values
    def corrected(nm, alpha, mask_idx):
        mu = R.mu.values[mask_idx]; d_ = alpha * np.nan_to_num(delta[nm][mask_idx]) if nm != "base" else 0
        return np.maximum(mu + d_, np.maximum(.05 * mu, .01))
    def evaluate(nm, alpha, full_metrics=True):
        P = np.full(len(R), np.nan); MD = np.full(len(R), np.nan); CR = np.full(len(R), np.nan)
        for j, p in enumerate(PR):
            i = np.where(ES & (R.pk.values == j))[0]
            if not len(i): continue
            mu = corrected(nm, alpha, i); ph = R.phi.values[i]; G = calrows(M, p, month[i], mu)
            po, pu, _ = C.price(p, mu, ph, R.line.values[i], G); P[i] = po / np.maximum(po + pu, 1e-9)
            if full_metrics:
                MD[i] = R.line.values[i] if nm == "line" else med_of(p, mu, ph, G); CR[i] = crps(p, mu, ph, G, R.actual.values[i])
        return P, MD, CR
    push = np.abs(R.actual.values - R.line.values) < 1e-9; over = (R.actual.values > R.line.values).astype(float)
    def ll(P, m_): p = np.clip(P[m_], 1e-4, 1 - 1e-4); return -np.mean(over[m_] * np.log(p) + (1 - over[m_]) * np.log(1 - p))
    # shift strength chosen on development main lines by log loss
    alphas = {}
    dv = ES & R.split.isin(["2024-25", "2025-26 dev"]).values & R.is_main.values & ~push
    for nm, env in (("own", "AL"), ("hist", "AH"), ("full", "AF"), ("ownY", "AY")):
        if os.environ.get(env): alphas[nm] = int(os.environ[env]) / 100; continue
        sc = {}
        for al_ in (.25, .5, .75, 1.0, 1.25):
            P, _, _ = evaluate(nm, al_, False); sc[al_] = ll(P, dv)
            emit("alpha", [dict(model=nm, alpha=al_, dev_logloss=sc[al_])])
        alphas[nm] = min(sc, key=sc.get)
    alphas["base"] = 0.; alphas["line"] = 1.0
    emit("alpha_chosen", [dict(model=k, alpha=v) for k, v in alphas.items()]); log("alphas", alphas)
    EV = {}
    for nm in ("base", "own", "ownY", "hist", "full", "line"):
        EV[nm] = evaluate(nm, alphas[nm]); log("scored", nm)
    pm = L[(L.side == "O") & L.p_mkt.notna()].groupby(["d", "pid", "prop", "line"]).p_mkt.median()
    R["p_mkt"] = pm.reindex(pd.MultiIndex.from_arrays([R.d, R.pid, R.prop, R.line])).values
    def metrics(P, MD, CR, m_):
        mp = m_ & ~push
        d = dict(n=int(m_.sum()), mae=np.mean(np.abs(MD[m_] - R.actual.values[m_])), bias=np.mean(MD[m_] - R.actual.values[m_]), crps=np.mean(CR[m_]), logloss=ll(P, mp), auc=auc(P[mp], over[mp]), mean_p_over=P[mp].mean(), hit_over=over[mp].mean())
        x = C.lgt(P[mp]); d["slope"] = C.logit_fit(x[:, None], over[mp], .001)[1] if np.std(x) > 1e-3 else np.nan
        return d
    groups_p = [(p, (R.prop == p).values) for p in PR] + [("MAIN", R.is_main.values), ("THIN", ~R.is_main.values), ("ALL", np.ones(len(R), bool))]
    for sp_ in sel_season + (["2025-26 all"] if STAGE == "dev" else []):
        sm = (R.season == "2025-26").values if sp_ == "2025-26 all" else (R.split == sp_).values
        for p, pmk in groups_p:
            m_ = ES & sm & pmk
            if m_.sum() < 300: continue
            for nm, (P, MD, CR) in EV.items(): emit("box", [dict(split=sp_, prop=p, model=nm, **metrics(P, MD, CR, m_))])
            mk = m_ & np.isfinite(R.p_mkt.values) & ~push
            if mk.sum() > 300:
                for nm, P in [("market", R.p_mkt.values)] + [(k, v[0]) for k, v in EV.items() if k != "line"]:
                    x = C.lgt(P[mk]); emit("priced", [dict(split=sp_, prop=p, model=nm, n=int(mk.sum()), logloss=ll(P, mk), auc=auc(P[mk], over[mk]), slope=C.logit_fit(x[:, None], over[mk], .001)[1])])
    # paired day-clustered intervals for the change against baseline
    days = R.d.values
    def boot(vals, d_, B=1000):
        u, inv = np.unique(d_, return_inverse=True); s = np.bincount(inv, vals); c = np.bincount(inv); r = np.random.default_rng(5); pick = r.integers(0, len(u), (B, len(u))); z_ = s[pick].sum(1) / c[pick].sum(1); return np.quantile(z_, [.025, .975])
    for sp_ in sel_season:
        for lab, pmk in (("MAIN", R.is_main.values), ("THIN", ~R.is_main.values)):
            m_ = ES & (R.split == sp_).values & pmk
            if m_.sum() < 300: continue
            mp = m_ & ~push; l0 = None
            for nm in ("base", "own", "ownY", "hist", "full"):
                P, MD, CR = EV[nm]; p = np.clip(P[mp], 1e-4, 1 - 1e-4); l = -(over[mp] * np.log(p) + (1 - over[mp]) * np.log(1 - p))
                ab = np.abs(MD[m_] - R.actual.values[m_])
                if nm == "base": l0, a0, c0 = l, ab, CR[m_]; continue
                r_ = dict(split=sp_, group=lab, model=nm)
                for tag, v, dd in (("d_logloss", l - l0, days[mp]), ("d_mae", ab - a0, days[m_]), ("d_crps", CR[m_] - c0, days[m_])):
                    lo_, hi_ = boot(v, dd); r_[tag] = v.mean(); r_[tag + "_lo"] = lo_; r_[tag + "_hi"] = hi_
                emit("box_delta", [r_])

    # ---- 5. selections: top 10 / top 20 Under per app-day
    key = pd.MultiIndex.from_arrays([R.d, R.pid, R.prop])
    U = L[(L.side == "U") & (L.playable == 1)].drop_duplicates(["app", "d", "pid", "prop", "line"]).copy()
    U["k"] = pd.Series(np.arange(len(R)), index=key).reindex(pd.MultiIndex.from_arrays([U.d, U.pid, U.prop])).values
    U = U[U.k.notna()].copy(); U["k"] = U.k.astype(int); U = U[have[U.k.values]]
    U["split"] = R.split.values[U.k]; U = U[U.split.isin(sel_season)].reset_index(drop=True)
    U = U[~((U.app.isin(["betr", "sleeper", "fliff"])) & (U["prop"] == "fantasy"))].reset_index(drop=True)
    pay = np.select([U.app == "prizepicks", U.app == "betr", U.app == "underdog"], [1 / .542, 1 / .5425, U.mult / .5358], U.mult)
    U["pay"] = pay.astype(float); U = U[np.isfinite(U.pay) & (U.pay > 1)].reset_index(drop=True)
    um = U.d.dt.strftime("%Y-%m").values; k_ = U.k.values
    for nm in ("base", "own", "ownY", "hist", "full"):
        sc = np.full(len(U), np.nan)
        for j, p in enumerate(PR):
            i = np.where(U["prop"].values == p)[0]
            if not len(i): continue
            mu = corrected(nm, alphas[nm], k_[i]); ph = R.phi.values[k_[i]]; po, pu, _ = C.price(p, mu, ph, U.line.values[i], calrows(M, p, um[i], mu)); sc[i] = pu / np.maximum(po + pu, 1e-9)
        U["s_" + nm] = sc
    U["s_market"] = U.p_mkt
    a_ = U.actual.values; ln = U.line.values; isp = np.isfinite(a_) & (np.abs(a_ - ln) < 1e-9)
    U["settled"] = np.isfinite(a_) & (U["void"].fillna(0).values == 0) & ~isp; U["hit"] = np.where(U.settled, (a_ < ln).astype(float), np.nan)
    U["profit"] = np.where(U.settled, np.where(a_ < ln, U.pay - 1, -1.0), 0.0); U["whole"] = np.abs(U.line - np.round(U.line)) < 1e-6
    U["tie"] = [hashlib.md5(f"{d}|{p}|{q}|{l}".encode()).hexdigest() for d, p, q, l in zip(U.d.dt.strftime("%Y-%m-%d"), U.pid, U["prop"], U.line)]
    SEL = {}
    for nm in ("base", "own", "ownY", "hist", "full", "market"):
        s = U[U["s_" + nm].notna()].sort_values(["app", "d", "s_" + nm, "tie"], ascending=[True, True, False, True]).drop_duplicates(["app", "d", "pid"])
        rk = s.groupby(["app", "d"]).cumcount()
        for N in (10, 20): SEL[(nm, N)] = s[rk < N]
    def day_ci(df, B=1000):
        g = df.groupby("d").agg(h=("hit", "sum"), s=("settled", "sum"), pr=("profit", "sum")); r = np.random.default_rng(5); pick = r.integers(0, len(g), (B, len(g)))
        s = np.maximum(g.s.values[pick].sum(1), 1); return np.quantile(g.h.values[pick].sum(1) / s, [.025, .975]), np.quantile(g.pr.values[pick].sum(1) / s, [.025, .975])
    def summ(df):
        s = df[df.settled]; return dict(n=len(s), days=s.d.nunique(), hit=s.hit.mean(), roi=s.profit.mean())
    for (nm, N), s in SEL.items():
        for (app, sp_), g in s.groupby(["app", "split"]):
            if g.settled.sum() < 100: continue
            (hl, hh), (rl, rh) = day_ci(g); r_ = dict(model=nm, top=N, app=app, split=sp_, **summ(g), hit_lo=hl, hit_hi=hh, roi_lo=rl, roi_hi=rh)
            for tag, gg in (("whole", g[g.whole]), ("half", g[~g.whole]), ("mainhalf", g[~g.whole & g["prop"].isin(MAIN)]), ("mainwhole", g[g.whole & g["prop"].isin(MAIN)]), ("thin", g[g["prop"].isin(THIN)])):
                x = summ(gg) if gg.settled.sum() else dict(n=0, hit=np.nan, roi=np.nan); r_[tag + "_n"] = x["n"]; r_[tag + "_hit"] = x["hit"]; r_[tag + "_roi"] = x["roi"]
            emit("select", [r_])
            if nm not in ("base", "market"):
                b = SEL[("base", N)]; b = b[(b.app == app) & (b.split == sp_)]
                x = g.groupby("d").agg(h=("hit", "sum"), s=("settled", "sum"), pr=("profit", "sum")); y_ = b.groupby("d").agg(h=("hit", "sum"), s=("settled", "sum"), pr=("profit", "sum"))
                j_ = x.join(y_, lsuffix="_n", rsuffix="_b", how="outer").fillna(0); r = np.random.default_rng(5); pick = r.integers(0, len(j_), (1000, len(j_)))
                def diff(col):
                    z_ = j_[col + "_n"].values[pick].sum(1) / np.maximum(j_.s_n.values[pick].sum(1), 1) - j_[col + "_b"].values[pick].sum(1) / np.maximum(j_.s_b.values[pick].sum(1), 1)
                    return np.quantile(z_, [.025, .975])
                (a1, a2), (c1, c2) = diff("h"), diff("pr")
                both = len(g.merge(b[["d", "pid", "prop", "line"]], on=["d", "pid", "prop", "line"]))
                emit("select_delta", [dict(model=nm, top=N, app=app, split=sp_, d_hit=g.hit.mean() - b.hit.mean(), d_hit_lo=a1, d_hit_hi=a2, d_roi=g[g.settled].profit.mean() - b[b.settled].profit.mean(), d_roi_lo=c1, d_roi_hi=c2, overlap=both / len(g))])
    # half-point MAIN lines only: is there any edge at all after the correction?
    HM = U[~U.whole & U["prop"].isin(MAIN)]
    for nm in ("base", "own", "ownY", "hist", "full", "market"):
        s = HM[HM["s_" + nm].notna()].sort_values(["app", "d", "s_" + nm, "tie"], ascending=[True, True, False, True]).drop_duplicates(["app", "d", "pid"]); rk = s.groupby(["app", "d"]).cumcount()
        for N in (10, 20):
            for (app, sp_), g in s[rk < N].groupby(["app", "split"]):
                if g.settled.sum() < 100: continue
                (hl, hh), (rl, rh) = day_ci(g); emit("select_mainhalf_only", [dict(model=nm, top=N, app=app, split=sp_, **summ(g), hit_lo=hl, hit_hi=hh, roi_lo=rl, roi_hi=rh)])
    log("selections")

    # ---- store
    c = C.conn(); run = STAGE
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_distill_out (run text, ord int, section text, data jsonb)")
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_distill_pred (run text, game_date date, player_id int, prop text, line real, base_med real, base_mean real, sd real, gap_own real, gap_hist real, gap_full real, z_outcome real)")
    c.execute("DELETE FROM nba_research.x2_distill_out WHERE run=%s", (run,)); c.execute("DELETE FROM nba_research.x2_distill_pred WHERE run=%s", (run,))
    with c.cursor() as cur, cur.copy("COPY nba_research.x2_distill_out (run,ord,section,data) FROM STDIN") as cp:
        for i, (s, d_) in enumerate(OUT): cp.write_row((run, i, s, json.dumps(d_, default=str)))
    keep = np.where(have & R.split.isin(sel_season).values)[0]
    nn = lambda v: None if not np.isfinite(v) else round(float(v), 4)
    with c.cursor() as cur, cur.copy("COPY nba_research.x2_distill_pred (run,game_date,player_id,prop,line,base_med,base_mean,sd,gap_own,gap_hist,gap_full,z_outcome) FROM STDIN") as cp:
        for i, d_, p, q_, l, me, mu, sd_ in zip(keep, R.d.dt.date.values[keep], R.pid.values[keep], R["prop"].values[keep], R.line.values[keep], R["med"].values[keep], R.mu.values[keep], R["sd"].values[keep]):
            cp.write_row((run, d_, int(p), q_, nn(l), nn(me), nn(mu), nn(sd_), nn(PRED["own"][i]), nn(PRED["hist"][i]), nn(PRED["full"][i]), nn(zhat[i])))
    log("stored", len(OUT), "result rows,", len(keep), "prediction rows")

if __name__ == "__main__":
    main()
