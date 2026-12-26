"""X2 UDBLEND7 (research only): independent attack/replication of the LATEWIN7 side finding
'Underdog 2-pick, blend ranker, top-10 LESS, afternoon board'. Does NOT import the study script.
Writes only nba_research.x2_udblend7_out (aggregates)."""
import json, math, os, sys, time
import numpy as np, pandas as pd, psycopg
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import nba_names as NN
T0 = time.time(); rng = np.random.default_rng(7)
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("set statement_timeout='900s'")
def q(s):
    with conn.cursor() as c:
        c.execute(s); return pd.DataFrame(c.fetchall(), columns=[d.name for d in c.description])
def log(*a): print(f"[{time.time()-T0:5.0f}s]", *a, flush=True)
OUT = []
def emit(sec, **r):
    def cl(v):
        if isinstance(v, (float, np.floating)): return None if not np.isfinite(v) else round(float(v), 4)
        if isinstance(v, np.integer): return int(v)
        if isinstance(v, np.bool_): return bool(v)
        return v
    d = {k: cl(v) for k, v in r.items()}
    OUT.append((sec, json.dumps(d))); print("OUT", sec, json.dumps(d), flush=True)

PID = {"points": 0, "rebounds": 1, "assists": 2, "threes": 3, "pra": 18, "pts_reb": 19, "pts_ast": 20, "reb_ast": 21}
PARTS = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes": ["fg3m"], "pra": ["pts", "reb", "ast"],
         "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"]}
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes",
      "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast"}
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "betonlineag", "bovada", "fanatics", "pinnacle"]
MONTHS = [m for m in pd.date_range("2024-10-01", "2026-12-01", freq="MS") if not (pd.Timestamp("2025-07-01") <= m < pd.Timestamp("2025-10-01") or pd.Timestamp("2026-07-01") <= m < pd.Timestamp("2026-10-01"))]
def season(d):
    d = pd.DatetimeIndex(d); return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))
def period(d):
    d = pd.DatetimeIndex(d); return np.where(d < "2026-02-01", "dev", np.where(d < "2026-07-01", "val", "test2627"))

MAPS = {}
for r in q("select to_char(month,'YYYY-MM') mo, prop_id, array_to_string(cuts,',') c, array_to_string(g,',') g from nba_research.x2_baseline_v2_maps where layer='D'").itertuples():
    MAPS[(r.mo, int(r.prop_id))] = (np.fromstring(r.c, sep=","), np.fromstring(r.g, sep=",").reshape(-1, 51))
def p_over(prop, mo, mu, phi, line):
    """re-implementation of nba_research.x2_bv2_px (negative binomial + monthly map), P(over | no push)."""
    out = np.full(len(mu), np.nan)
    for i in range(len(mu)):
        m = max(mu[i], .003); ph = max(phi[i], 1.02); r = m / (ph - 1); t = math.exp(-r * math.log(ph)); f = f1 = 0.0
        k = int(math.floor(line[i] + 1e-6)); whole = abs(line[i] - round(line[i])) < 1e-6
        for j in range(k + 1):
            f1 = f; f += t; t *= (j + r) / (j + 1) * (1 - 1 / ph)
        mp = MAPS.get((mo, PID[prop]))
        g = None
        if mp is not None: g = mp[1][min(int((m > mp[0]).sum()), len(mp[1]) - 1)]
        def gm(x):
            if g is None: return min(max(x, 0), 1)
            y = min(max(x, 0), 1) * 50; a = min(int(y), 49); return g[a] + (y - a) * (g[a + 1] - g[a])
        F = gm(f); F1 = gm(f1) if whole else F
        over = 1 - F; under = F1
        out[i] = over / max(over + under, 1e-9)
    return out

# ---------------- raw loads
XL = []; legs = []
for m in MONTHS:
    a, b = m.date(), (m + pd.offsets.MonthBegin(1)).date()
    w = f"game_date>='{a}' and game_date<'{b}'"
    B = q(f"""select game_date d, event_id, bookmaker bk, market_key mk, player, left(side,1) side, line::float8 line, price::float8 price, multiplier::float8 mult, snapshot_ts ts, commence_time tip
      from nba_market.board_snapshots where {w} and snapshot_label='window' and line is not null and bookmaker in ('underdog','{"','".join(BOOKS)}') and market_key in ('{"','".join(MK)}')""")
    if not len(B): continue
    x = q(f"""select game_date d, app, name_key nk, prop, left(upper(side),1) side, line::float8 line, player_id pid, team, game_id gid, side_status ss, special sp, coalesce(prediction_market,false) pm,
       line_type lt, is_alt, mult::float8 xm, p_mkt::float8 xmkt, commence_time xtip, snapshot_ts xts from nba_research.x2_legs where {w}""")
    v = q(f"""select game_date d, player_id pid, game_id gid, team_id team, exp_out, status, {",".join(f"mean[{i+1}]::float8 m_{k}, phi[{i+1}]/1000.0::float8 h_{k}" for k, i in PID.items())}
       from nba_research.x2_baseline_v2_rows where layer='D' and {w}""")
    av = q(f"select game_date d, player_id::int pid from nba_research.x2_late_minutes where cut='std' and {w}")
    st = q(f"select game_date d, name_key nk, prop, line::float8 line, side, status stt from nba_research.x2_settle_legs where app='underdog' and {w}")
    for df in (B, x, v, av, st): df["d"] = pd.to_datetime(df.d)
    B["prop"] = B.mk.map(MK)
    for c in ("line", "price", "mult"): B[c] = pd.to_numeric(B[c]).astype(float)
    cache = {}
    B["nk"] = [cache.get(p) or cache.setdefault(p, NN.norm_name(p)) for p in B.player]
    ids = x.dropna(subset=["pid"]).drop_duplicates(["d", "nk"])[["d", "nk", "pid"]]
    days = {d: set(g.nk) for d, g in ids.groupby("d")}
    ali = {}
    for d, n in B[["d", "nk"]].drop_duplicates().itertuples(index=False):
        s_ = days.get(d, set())
        if n not in s_:
            r_, _ = NN.resolve(n, s_, None)
            if r_: ali[(d, n)] = r_
    B["nk"] = [ali.get((d, n), n) for d, n in zip(B.d, B.nk)]
    B["ts"] = pd.to_datetime(B.ts, utc=True); B["tip"] = pd.to_datetime(B.tip, utc=True)
    B = B[B.ts < B.tip]
    U = B[B.bk == "underdog"].sort_values("ts", kind="mergesort")
    U = U[U.ts == U.groupby(["d", "nk", "prop", "side"]).ts.transform("max")].copy()
    U["dist"] = np.abs(U["mult"].fillna(1.0) - 1.0)
    U = U.sort_values(["dist", "line"], kind="mergesort").drop_duplicates(["d", "nk", "prop", "side"])
    K = B[(B.bk != "underdog") & B.price.notna()].sort_values("ts", kind="mergesort").drop_duplicates(["d", "bk", "nk", "prop", "line", "side"], keep="last")
    K = K.assign(ip=np.where(K.price > 0, 100 / (K.price + 100), -K.price / (-K.price + 100)))
    o = K[K.side == "O"].merge(K[K.side == "U"], on=["d", "bk", "nk", "prop", "line"], suffixes=("_o", "_u"))
    o["po"] = o.ip_o / (o.ip_o + o.ip_u)
    bk = o.groupby(["d", "nk", "prop", "line"], as_index=False).agg(po=("po", "mean"), nb=("po", "size"), bts=("ts_o", "max"))
    U = U.merge(bk, on=["d", "nk", "prop", "line"], how="left").merge(ids, on=["d", "nk"], how="inner")
    v = v.drop_duplicates(["d", "pid"])
    U = U.merge(v, on=["d", "pid"], how="inner")
    av["in_std"] = True
    U = U.merge(av.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    pb = np.full(len(U), np.nan)
    mo = a.strftime("%Y-%m")
    for k in PID:
        s = np.flatnonzero((U["prop"] == k).values)
        pb[s] = p_over(k, mo, U["m_" + k].values[s], U["h_" + k].values[s], U.line.values[s])
    U["p_base"] = np.where(U.side == "O", pb, 1 - pb)
    U["mkt"] = np.where(U.side == "O", U.po, 1 - U.po)
    U = U.drop(columns=[c for c in U.columns if c[:2] in ("m_", "h_")])
    # playability evidence: the same line in x2_legs
    ev = x[x.app == "underdog"].sort_values("ss").drop_duplicates(["d", "nk", "prop", "side", "line"])[["d", "nk", "prop", "side", "line", "ss", "sp", "pm"]]
    U = U.merge(ev, on=["d", "nk", "prop", "side", "line"], how="left")
    U = U.merge(st.drop_duplicates(["d", "nk", "prop", "line", "side"]), on=["d", "nk", "prop", "line", "side"], how="left")
    # close-board games (the study's coverage filter)
    cl = q(f"select distinct game_date d, commence_time tip from nba_market.board_snapshots where {w} and snapshot_label='close' and bookmaker='underdog' and market_key='player_points' and snapshot_ts<commence_time and commence_time-snapshot_ts between interval '15 min' and interval '90 min'")
    cl["d"] = pd.to_datetime(cl.d); cl["tip"] = pd.to_datetime(cl.tip, utc=True); cl["has_close"] = True
    U = U.merge(cl.drop_duplicates(), on=["d", "tip"], how="left")
    cols = ["d", "nk", "pid", "gid", "team", "prop", "side", "line", "mult", "mkt", "nb", "p_base", "ts", "tip", "bts", "in_std", "exp_out", "ss", "sp", "pm", "stt", "has_close"]
    legs.append(U[cols])
    # loader B: x2_legs main lines, its own stored p_mkt
    y = x[(x.app == "underdog") & (~x.is_alt.fillna(False).astype(bool)) & x["lt"].isin(["regular", "lower_payout", "higher_payout"]) & x.pid.notna() & x["prop"].isin(PID)].copy()
    y = y.sort_values("xts").drop_duplicates(["d", "pid", "prop", "side"], keep="last")
    y = y.drop(columns=["gid", "team"]).merge(v, on=["d", "pid"], how="inner").merge(av.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    pb = np.full(len(y), np.nan)
    for k in PID:
        s = np.flatnonzero((y["prop"] == k).values)
        pb[s] = p_over(k, mo, y["m_" + k].values[s], y["h_" + k].values[s], y.line.values[s])
    y["p_base"] = np.where(y.side == "O", pb, 1 - pb)
    y = y.merge(st.drop_duplicates(["d", "nk", "prop", "line", "side"]), on=["d", "nk", "prop", "line", "side"], how="left")
    y["mult"] = y.xm; y["mkt"] = y.xmkt; y["ts"] = pd.to_datetime(y.xts, utc=True); y["tip"] = pd.to_datetime(y.xtip, utc=True); y["bts"] = y.ts; y["nb"] = np.nan; y["has_close"] = True
    XL.append(y[cols])
    log(mo, len(U), len(y))
L = pd.concat(legs, ignore_index=True); LB = pd.concat(XL, ignore_index=True)
GL = q("""select replace(nba_player_id::text,'nba_','')::int pid, game_date d, "min"::float8 mn, pts::float8 pts, reb::float8 reb, ast::float8 ast, fg3m::float8 fg3m from nba_stats.player_game_log where game_date>='2024-10-01' and "min">0
 union all select replace(nba_player_id::text,'nba_','')::int, game_date, "min"::float8, pts::float8, reb::float8, ast::float8, fg3m::float8 from nba_stats.player_game_log_postseason where game_date>='2024-10-01' and "min">0""")
GL["d"] = pd.to_datetime(GL.d); GL = GL.drop_duplicates(["pid", "d"])

def finish(L, name):
    L = L.merge(GL, on=["pid", "d"], how="left")
    y = np.full(len(L), np.nan)
    for k, ps in PARTS.items():
        s = (L["prop"] == k).values; y[s] = sum(L[p] for p in ps).values[s]
    box = np.where(np.isnan(y), "V", np.where(np.abs(y - L.line) < 1e-9, "T", np.where(np.where(L.side == "O", y > L.line, y < L.line), "W", "L")))
    has = L.stt.notna()
    emit("settle_match", loader=name, legs=len(L), official_matched=float(has.mean()), agree_box=float((L.stt[has].astype(str).values == box[has.values]).mean()))
    st = np.where(has, L.stt.astype(str), box)
    L["st"] = np.where(st == "W", 1, np.where(st == "L", 0, -1)).astype(int)
    L["y"] = y
    L["season"] = season(L.d.values); L["per"] = period(L.d.values)
    for c in ("in_std", "exp_out", "has_close"): L[c] = L[c].fillna(False).astype(bool)
    L["pm"] = L.pm.fillna(False).astype(bool)
    L["um"] = np.where(L["mult"] > 0, L["mult"], 1.0)
    L = L[L.p_base.notna()]
    # X2_CORR7 defect filter (no outcome used): lines below 0, and promo lines stored as regular (p_mkt >= .62 at 1.0x or unknown multiplier)
    neg = L.line < 0; promo = (L.mkt >= .62) & (L["mult"].isna() | (L["mult"] >= .999)) & ~neg
    for se, g in L.groupby("season"):
        emit("defects", loader=name, season=se, legs=len(g), neg_line=int(neg[g.index].sum()), promo62=int(promo[g.index].sum()), promo62_under=int((promo[g.index] & (g.side == "U")).sum()))
    L = L[~neg & ~promo].reset_index(drop=True)
    L["et_h"] = L.ts.dt.tz_convert("America/New_York").dt.hour + L.ts.dt.tz_convert("America/New_York").dt.minute / 60
    return L
L = finish(L, "board"); LB = finish(LB, "x2_legs")

# ---------------- price model from 2026-27 (the only season with stored Underdog multipliers)
n = L[(L.season == "2026-27") & L.mkt.notna() & (L["mult"] > 0)]
edges = np.array([0, .36, .40, .44, .46, .48, .49, .50, .51, .52, .54, .56, .58, .62, .66, 1.0])
cen, med = [], []
for lo_, hi_ in zip(edges[:-1], edges[1:]):
    s = n[(n.mkt > lo_) & (n.mkt <= hi_)]
    if len(s) >= 40:
        cen.append(s.mkt.mean()); med.append(s["mult"].median())
        emit("price_curve", p=s.mkt.mean(), mult=s["mult"].median(), share_1x=float((s["mult"] == 1).mean()), n=len(s))
cen, med = np.array(cen), np.array(med); m50 = float(np.interp(.5, cen, med))
for se, g in L.groupby("season"):
    pr = g[g.mkt.notna()]
    emit("universe", season=se, legs=len(g), days=g.d.nunique(), priced=float(g.mkt.notna().mean()), tilt2=float((abs(pr.mkt - .5) > .02).mean()), tilt4=float((abs(pr.mkt - .5) > .04).mean()),
         mult_missing=float(g["mult"].isna().mean()), mult_1x=float((g["mult"] == 1).mean()), book_after_ud=float((g.bts > g.ts + pd.Timedelta("5min")).mean()), ud_capture_before_news=float((g.et_h < 15.33).mean()), ud_et_med=float(g.et_h.median()))

# ---------------- selection
def OPEN(T): return (T.season != "2026-27") | ((T.ss == 1) & (T.sp == 0) & ~T.pm)
def pool(L, w=.5, mm="asis", play="strict", avail="std", close=False, latefix=False):
    T = L
    T = T[T.in_std] if avail == "std" else T[~T.exp_out]
    if play == "strict": T = T[OPEN(T)]
    elif play == "open": T = T[(T.season != "2026-27") | ((T.ss == 1) & (T.sp == 0))]
    if close: T = T[T.has_close]
    if latefix: T = T[(T.et_h >= 15.33)]
    T = T.copy()
    if mm == "only1x": T = T[(T.season != "2026-27") | (T["mult"] == 1)].copy()
    old = (T.season != "2026-27").values
    um = T.um.values.copy()
    pm_ = T.mkt.values
    if mm == "shade": um = np.where(old, np.interp(np.where(np.isnan(pm_), .5, pm_), cen, med), um)
    if mm == "shaderel": um = np.where(old, np.interp(np.where(np.isnan(pm_), .5, pm_), cen, med) / m50, um)
    if mm == "hair3": um = np.where(old, um * .97, um)
    T["um"] = um
    lg = lambda v: np.log(np.clip(v, .02, .98) / (1 - np.clip(v, .02, .98)))
    pb = np.clip(T.p_base.values, .02, .98)
    p = np.where(np.isnan(pm_), pb, 1 / (1 + np.exp(-((1 - w) * lg(pb) + w * lg(np.where(np.isnan(pm_), .5, pm_))))))
    T["p"] = p
    T["score"] = p * um
    return T.sort_values(["d", "score", "pid", "prop"], ascending=[True, False, True, True], kind="mergesort")
SD = {"less": ["U"], "more": ["O"], "both": ["U", "O"]}
def top(T, side, N):
    T = T[T.side.isin(SD[side])].drop_duplicates(["d", "pid"])
    return T.groupby("d", sort=False).head(N).reset_index(drop=True)
G = L.groupby(["d", "gid"], as_index=False).tip.median().sort_values(["d", "tip", "gid"])
wv, prev, first, c = [], None, None, 0
for r in G.itertuples():
    if r.d != prev: prev, first, c = r.d, r.tip, 0
    elif (r.tip - first).total_seconds() > 600: first, c = r.tip, c + 1
    wv.append(c)
G["wave"] = wv; WAVE = G[["d", "gid", "wave"]]
def top_wave(T, side, N):
    """the study's quota: N split over tip waves (10 min) by share of games."""
    T = T[T.side.isin(SD[side])].drop_duplicates(["d", "pid"])
    T = T.merge(WAVE, on=["d", "gid"], how="inner").sort_values(["d", "score", "pid", "prop"], ascending=[True, False, True, True], kind="mergesort")
    rank = T.groupby(["d", "wave"]).cumcount()
    ng = WAVE.groupby("d").size().to_dict(); nw = WAVE.groupby(["d", "wave"]).size().to_dict()
    k = np.array([max(1, int(N * nw[(d, w_)] / ng[d] + .5)) for d, w_ in zip(T.d, T.wave)])
    return T[rank.values < k].reset_index(drop=True)

# ---------------- grouping: returns array of leg positions (S x size)
def group(S, size, how, seed=0):
    r = np.random.default_rng(seed); out = []
    team = S.team.values
    keys = ["d", "wave"] if how == "wave" else ["d"]
    for _, ix in S.groupby(keys, sort=False).indices.items():
        left = list(ix)
        if how == "random": r.shuffle(left)
        while len(left) >= size:
            sl = [left[0]]
            cand = left[1:][::-1] if how == "bestworst" else left[1:]
            for x in cand:
                if len(sl) == size: break
                if len(sl) == size - 1 and len({team[z] for z in sl} | {team[x]}) < 2: continue
                sl.append(x)
            if len(sl) < size: left = left[1:]; continue
            out.append(sl); left = [z for z in left if z not in sl]
    return np.array(out, dtype=int).reshape(-1, size)
def second_pass(S, first):
    used = {tuple(sorted(p)) for p in first}; out = []; team = S.team.values
    for _, ix in S.groupby("d", sort=False).indices.items():
        left = list(ix)
        while len(left) >= 2:
            a = left[0]
            c_ = [x for x in left[1:] if team[x] != team[a] and tuple(sorted((a, x))) not in used]
            if not c_: left = left[1:]; continue
            out.append([a, c_[0]]); left = [z for z in left[1:] if z != c_[0]]
    return np.array(out, dtype=int).reshape(-1, 2)

# ---------------- payout
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}
def arrays(S, I):
    d = S.d.values[I[:, 0]]
    gid = S.gid.values[I].astype(np.int64); team = S.team.values[I].astype(np.int64)
    return d, S.um.values[I], gid, team
def pay(st, um, gid, team, d, dated=False):
    """multiple of stake per slip. st,um,gid,team are S x n."""
    S_, n = st.shape
    if S_ == 0: return np.zeros(0)
    if n == 2:
        base = np.where(dated & (d < np.datetime64("2026-02-20")), 3.0, 3.5)
        sg = np.where(gid[:, 0] == gid[:, 1], .963, 1.0)
        v = np.floor(base * um[:, 0] * um[:, 1] * sg * 100 + 1e-6) / 100
        return np.where((st < 0).any(1), 1.0, np.where((st == 1).all(1), v, 0.0))
    out = np.zeros(S_)
    for i in range(S_):
        live = st[i] >= 0; r = int(live.sum()); tm = team[i][live]
        if r < 2 or (r < n and len(set(tm)) < 2): out[i] = 1.0; continue
        miss = int((st[i][live] == 0).sum()); m = float(np.prod(um[i][live]))
        f = .9 ** (len(tm) - len(set(tm)))
        if r == 2: out[i] = 0 if miss else math.floor(3.5 * m * 100 + 1e-6) / 100
        elif miss < len(FLEX[r]): out[i] = math.floor(FLEX[r][miss] * m * f * 100 + 1e-6) / 100
    return out

def boot(num, den, B=2000):
    if len(num) < 5: return np.nan, np.nan
    ix = rng.integers(0, len(num), (B, len(num)))
    return tuple(np.quantile(num[ix].sum(1) / np.maximum(den[ix].sum(1), 1), [.025, .975]))
def stats(sec, S, I, dated=False, risk=False, **kw):
    if len(I) == 0: return
    d, um, gid, team = arrays(S, I)
    p = pay(S.st.values[I], um, gid, team, d, dated)
    R = pd.DataFrame({"d": d, "p": p - 1, "w": (p > 1).astype(int), "n": 1})
    D = R.groupby("d").sum()
    D = D.reindex(pd.DatetimeIndex(sorted(S.d.unique())), fill_value=0)
    sea = season(D.index.values); per = period(D.index.values)
    sets = [("all", np.ones(len(D), bool))]
    sets += [(s, sea == s) for s in ("2024-25", "2025-26", "2026-27")]
    sets += [(s, per == s) for s in ("dev", "val")]
    for name, m in sets:
        x = D[m]
        if x.n.sum() < 5: continue
        lo, hi = boot(x.p.values, x.n.values)
        r = dict(kw, split=name, slips=int(x.n.sum()), per_day=x.n.sum() / len(x), roi=x.p.sum() / x.n.sum(), lo=lo, hi=hi)
        if risk:
            pnl = 2 * x.p.values; cum = np.cumsum(pnl)
            r["profit"] = cum[-1]; r["dd"] = float((np.maximum.accumulate(np.maximum(cum, 0)) - cum).max())
            a_ = b_ = ls = dr = 0
            for pp, ww, nn in zip(x.p.values, x.w.values, x.n.values):
                if nn > 0:
                    a_ = a_ + 1 if pp < -1e-9 else 0; b_ = 0 if ww > 0 else b_ + 1
                ls, dr = max(ls, a_), max(dr, b_)
            r["lose_run"] = ls; r["drought"] = dr; r["losing_days"] = float((x.p[x.n > 0] < -1e-9).mean())
            paths = pnl[rng.integers(0, len(pnl), (4000, 170))].cumsum(1)
            dds = (np.maximum.accumulate(np.maximum(paths, 0), 1) - paths).max(1)
            r["dd170_p50"] = float(np.median(dds)); r["dd170_p95"] = float(np.quantile(dds, .95)); r["bankroll"] = float(np.quantile(dds, .95) / .25)
        emit(sec, **r)

# ---------------- 1. reproduce the cell, then step the rules on one at a time
for loader, LL in (("board", L), ("x2_legs", LB)):
    P = pool(LL, close=(loader == "board"), play="open")
    S = top_wave(P, "less", 10); I = group(S, 2, "wave")
    stats("repro", S, I, loader=loader, step="0_study_like")
    stats("repro", S, I, dated=True, loader=loader, step="1_dated_3x")
    for close in ((True, False) if loader == "board" else (False,)):
        P = pool(LL, close=close)
        for how in ("wave", "adjacent"):
            S = top_wave(P, "less", 10) if how == "wave" else top(P, "less", 10)
            I = group(S, 2, how)
            for dated in (False, True):
                stats("steps", S, I, dated=dated, loader=loader, close_filter=close, pairing=how, dated_pay=dated, risk=True)

# ---------------- 2. pairings (strict pool, day top 10, all games)
for wname, w in (("blend", .5), ("base", 0.0)):
    S = top(pool(L, w=w), "less", 10)
    for dated in (False, True):
        for how in ("adjacent", "bestworst"):
            stats("pairing", S, group(S, 2, how), dated=dated, ranker=wname, how=how, dated_pay=dated, risk=True)
        acc = []
        for k in range(200):
            I = group(S, 2, "random", seed=k); d, um, gid, team = arrays(S, I); p = pay(S.st.values[I], um, gid, team, d, dated) - 1
            se = season(d); pe = period(d)
            acc.append([p.mean()] + [p[se == s].mean() if (se == s).any() else np.nan for s in ("2024-25", "2025-26", "2026-27")] + [p[pe == s].mean() for s in ("dev", "val")])
        a = np.array(acc)
        for j, nm in enumerate(("all", "2024-25", "2025-26", "2026-27", "dev", "val")):
            emit("pair_random", ranker=wname, dated_pay=dated, split=nm, mean=np.nanmean(a[:, j]), p05=np.nanquantile(a[:, j], .05), p95=np.nanquantile(a[:, j], .95))

# ---------------- 3. neighbours
for w in (0, .1, .25, .4, .5, .6, .75, .9, 1.0):
    Pw = pool(L, w=w)
    for N in (5, 8, 10, 12, 15, 20):
        for side in ("less", "more", "both"):
            if not (side == "less" or (N == 10 and w in (0, .5))): continue
            S = top(Pw, side, N)
            for dated in (False, True):
                stats("grid", S, group(S, 2, "adjacent"), dated=dated, w=w, N=N, side=side, st="2std", dated_pay=dated)
            stats("grid", S, group(S, 3, "adjacent"), w=w, N=N, side=side, st="3flex", dated_pay=False)
    log("grid", w)
# per leg
for w in (0, .25, .5, .75, 1.0):
    Pw = pool(L, w=w)
    for N in (5, 10, 15, 20):
        S = top(Pw, "less", N); S = S[S.st >= 0]
        for nm, x in [("all", S)] + list(S.groupby("season")) + [(s, g) for s, g in S.groupby("per") if s != "test2627"]:
            D = x.groupby("d").st.agg(["sum", "size"]); lo, hi = boot(D["sum"].values, D["size"].values)
            emit("leg", w=w, N=N, split=nm, legs=len(x), hit=x.st.mean(), lo=lo, hi=hi, mean_um=x.um.mean(), priced=float(x.mkt.notna().mean()))
# what the blend changes
a_ = top(pool(L, w=.5), "less", 10); b_ = top(pool(L, w=0), "less", 10)
kb = set(zip(b_.d, b_.pid, b_["prop"])); ka = set(zip(a_.d, a_.pid, a_["prop"]))
for nm, T, other in (("blend", a_, kb), ("base", b_, ka)):
    T = T.assign(only=[(d, p, pr) not in other for d, p, pr in zip(T.d, T.pid, T["prop"])])
    T = T[T.st >= 0].copy()
    T["bucket"] = np.where(T.mkt.isna(), "unpriced", np.where(T.mkt > .52, "mkt>.52", np.where(T.mkt > .50, "mkt.50-.52", np.where(T.mkt > .48, "mkt.48-.50", "mkt<=.48"))))
    for (se, only), x in T.groupby(["season", "only"]): emit("diff_legs", ranker=nm, season=se, only_in_this=bool(only), legs=len(x), hit=x.st.mean(), um=x.um.mean())
    for (se, bkt), x in T.groupby(["season", "bucket"]): emit("mkt_bucket", ranker=nm, season=se, bucket=bkt, legs=len(x), hit=x.st.mean(), um=x.um.mean())
    T["mult_band"] = np.where(T.um == 1, "1.0", np.where(T.um < 1, "<1", ">1"))
    for (se, bnd), x in T[T.season == "2026-27"].groupby(["season", "mult_band"]): emit("mult_band", ranker=nm, band=bnd, legs=len(x), hit=x.st.mean(), um=x.um.mean(), ret_per_leg=float((x.st * x.um * math.sqrt(3.5) - 1).mean()))
    for (se, pr), x in T.groupby(["season", "prop"]): emit("prop", ranker=nm, season=se, prop=pr, legs=len(x), hit=x.st.mean())

# ---------------- 4. honest weight choice: development only
for w in np.round(np.arange(0, 1.01, .05), 2):
    S = top(pool(L, w=float(w)), "less", 10); I = group(S, 2, "adjacent"); d, um, gid, team = arrays(S, I)
    p = pay(S.st.values[I], um, gid, team, d) - 1; pe = period(d); lg_ = S[S.st >= 0]
    emit("wfit", w=float(w), dev_slip=p[pe == "dev"].mean(), val_slip=p[pe == "val"].mean(), t2627_slip=p[pe == "test2627"].mean(),
         dev_leg=lg_[lg_.per == "dev"].st.mean(), val_leg=lg_[lg_.per == "val"].st.mean(), t2627_leg=lg_[lg_.per == "test2627"].st.mean())
# log-loss of w on all priced legs (no selection)
def lg(v): return np.log(np.clip(v, .02, .98) / (1 - np.clip(v, .02, .98)))
for name in ("dev", "val", "test2627"):
    g = L[(L.per == name) & L.mkt.notna() & (L.st >= 0) & L.in_std]
    for w in (0, .25, .5, .75, 1.0):
        p = 1 / (1 + np.exp(-((1 - w) * lg(g.p_base.values) + w * lg(g.mkt.values))))
        emit("logloss", per=name, w=w, ll=float(-(g.st * np.log(p) + (1 - g.st) * np.log(1 - p)).mean()), legs=len(g))

# ---------------- 5. attacks on price and data
for mm in ("asis", "hair3", "shaderel", "shade", "only1x"):
    for w in (0, .5):
        S = top(pool(L, w=w, mm=mm), "less", 10)
        for dated in (False, True):
            stats("price_attack", S, group(S, 2, "adjacent"), dated=dated, mm=mm, w=w, dated_pay=dated)
for name, kw in (("exp_out_filter", dict(avail="expout")), ("drop_capture_before_news", dict(latefix=True)), ("26_27_with_prediction_legs", dict(play="open")), ("26_27_no_playability", dict(play="none")), ("close_games_only", dict(close=True))):
    for w in (0, .5):
        S = top(pool(L, w=w, **kw), "less", 10); stats("data_attack", S, group(S, 2, "adjacent"), name=name, w=w)
# book quotes not later than the Underdog capture
L2 = L.copy(); L2.loc[L2.bts > L2.ts + pd.Timedelta("5min"), "mkt"] = np.nan
S = top(pool(L2), "less", 10); stats("data_attack", S, group(S, 2, "adjacent"), name="no_book_after_ud_capture", w=.5)

# ---------------- 6. frozen rule risk table (w .5, day top 10, adjacent pairs) and baseline control; all structures
for wname, w in (("blend", .5), ("base", 0.0)):
    for mm in ("asis", "only1x"):
        S = top(pool(L, w=w, mm=mm), "less", 10); I1 = group(S, 2, "adjacent"); I2 = np.vstack([I1, second_pass(S, I1)])
        for dated in (False, True):
            stats("risk", S, I1, dated=dated, risk=True, ranker=wname, mm=mm, legs_used=1, dated_pay=dated)
            stats("risk", S, I2, dated=dated, risk=True, ranker=wname, mm=mm, legs_used=2, dated_pay=dated)
    S = top(pool(L, w=w), "less", 10)
    for n_ in (3, 4, 5, 6):
        stats("flex", S, group(S, n_, "adjacent"), risk=True, ranker=wname, n=n_)
# paired blend minus base per day
for dated in (False, True):
    D = []
    for w in (.5, 0):
        S = top(pool(L, w=w), "less", 10); I = group(S, 2, "adjacent"); d, um, gid, team = arrays(S, I)
        D.append(pd.DataFrame({"d": d, "p": pay(S.st.values[I], um, gid, team, d, dated) - 1}).groupby("d").p.agg(["sum", "size"]))
    j = D[0].join(D[1], how="inner", lsuffix="_a", rsuffix="_b")
    for nm, m in [("all", np.ones(len(j), bool))] + [(s, season(j.index.values) == s) for s in ("2024-25", "2025-26", "2026-27")]:
        x = j[m]; ix = rng.integers(0, len(x), (4000, len(x)))
        v = x.sum_a.values[ix].sum(1) / x.size_a.values[ix].sum(1) - x.sum_b.values[ix].sum(1) / x.size_b.values[ix].sum(1)
        emit("paired", dated_pay=dated, split=nm, diff=x.sum_a.sum() / x.size_a.sum() - x.sum_b.sum() / x.size_b.sum(), lo=np.quantile(v, .025), hi=np.quantile(v, .975), p_le0=float((v <= 0).mean()))
# random control: same days, random eligible LESS players
P = pool(L); P = P[P.side == "U"]
acc = []
for k in range(200):
    r = np.random.default_rng(1000 + k)
    T = P.iloc[r.permutation(len(P))].drop_duplicates(["d", "pid"]).groupby("d", sort=False).head(10).sort_values("d", kind="mergesort").reset_index(drop=True)
    I = group(T, 2, "adjacent"); d, um, gid, team = arrays(T, I); st = T.st.values[I]
    a3 = pay(st, um, gid, team, d) - 1; ad = pay(st, um, gid, team, d, True) - 1; se = season(d)
    acc.append([a3.mean(), ad.mean()] + [a3[se == s].mean() for s in ("2024-25", "2025-26", "2026-27")])
a = np.array(acc)
for j, nm in enumerate(("all_3.5x", "all_dated", "2024-25", "2025-26", "2026-27")):
    emit("random", split=nm, mean=a[:, j].mean(), p95=np.quantile(a[:, j], .95), mx=a[:, j].max())

# ---------------- 7. multiplicity: study cells, and permutation of results within (day, side) over a grid, 500 times
try:
    X = q("select j->>'kind' k, j->>'n' n, (j->>'roi')::float8 roi from nba_research.x2_latewin7_out where stage='all' and section='slip' and j->>'app'='underdog' and j->>'split'='all'")
    p2 = X.roi[(X.k == "power") & (X.n == "2")]
    emit("study_cells", cells=len(X), share_ge_1395=float((X.roi >= .1395).mean()), n_ge=int((X.roi >= .1395).sum()), median=X.roi.median(), p95=X.roi.quantile(.95), p99=X.roi.quantile(.99), mx=X.roi.max(),
         p2_cells=len(p2), p2_median=p2.median(), p2_max=p2.max())
except Exception as e:
    emit("study_cells", error=str(e)[:200])
base_pool = pool(L)
base_pool["rid"] = np.arange(len(base_pool))
ST0 = base_pool.st.values.copy()
grp = base_pool.groupby(["d", "side"], sort=False).indices
CELLS = []; FAM = []
def addcell(fam, S, I):
    if len(I) < 100: return
    d, um, gid, team = arrays(S, I); CELLS.append((S.rid.values[I], um, gid, team, d)); FAM.append(fam)
for w in (0, .25, .5, .75, 1.0):
    mk_ = base_pool.mkt.values
    pb = base_pool.p_base.values
    p = np.where(np.isnan(mk_), np.clip(pb, .02, .98), 1 / (1 + np.exp(-((1 - w) * lg(pb) + w * lg(np.where(np.isnan(mk_), .5, mk_))))))
    Pw = base_pool.assign(score=p * base_pool.um.values).sort_values(["d", "score", "pid", "prop"], ascending=[True, False, True, True], kind="mergesort")
    for side in ("less", "more", "both"):
        for N in (5, 10, 15, 20):
            S = top(Pw, side, N)
            addcell(("study_like" if w in (0, .5) and N in (10, 20) else "wide"), S, group(S, 2, "adjacent"))
            if w in (0, .5) and N in (10, 20):
                for n_ in (3, 4): addcell("study_like", S, group(S, n_, "adjacent"))
log("cells", len(CELLS))
def cell_roi(st):
    out = []
    for I, um, gid, team, d in CELLS:
        s = st[I]
        if I.shape[1] == 2: out.append(pay(s, um, gid, team, d).mean() - 1)
        else:
            n_ = I.shape[1]; miss = (s == 0).sum(1); void = (s < 0).any(1)
            tab = FLEX[n_]; v = np.where(miss == 0, tab[0], np.where(miss == 1, tab[1], 0.0)) * np.prod(um, 1)
            out.append(np.where(void, 1.0, v).mean() - 1)
    return np.array(out)
obs = cell_roi(ST0); mx_all = []; mx_s = []; mean_ = np.zeros(len(CELLS))
study = np.array([f == "study_like" for f in FAM])
for k in range(500):
    st = ST0.copy()
    for ix in grp.values(): st[ix] = ST0[rng.permutation(ix)]
    r = cell_roi(st); mx_all.append(r.max()); mx_s.append(r[study].max()); mean_ += r
    if k % 100 == 0: log("perm", k)
mean_ /= 500
for nm, m, mx in (("study_like", study, np.array(mx_s)), ("all_grid", np.ones(len(CELLS), bool), np.array(mx_all))):
    emit("perm", family=nm, cells=int(m.sum()), obs_max=obs[m].max(), obs_median=np.median(obs[m]), null_mean_roi=mean_[m].mean(), null_best_median=np.median(mx), null_best_p95=np.quantile(mx, .95), null_best_max=mx.max(),
         p_best_ge_1395=float((mx >= .1395).mean()), p_best_ge_obsmax=float((mx >= obs[m].max()).mean()))

# ---------------- 8. spot checks
S = top(pool(L), "less", 10); I = group(S, 2, "adjacent")
for k in (10, len(I) // 2, len(I) - 5):
    d, um, gid, team = arrays(S, I[k:k + 1])
    rows = S.iloc[I[k]]
    emit("spot", date=str(rows.d.iloc[0].date()), pay35=float(pay(S.st.values[I[k:k + 1]], um, gid, team, d)[0]),
         legs=[dict(nk=z.nk, pid=int(z.pid), prop=getattr(z, "prop"), line=z.line, side=z.side, p_base=round(z.p_base, 4), mkt=None if np.isnan(z.mkt) else round(z.mkt, 4), mult=None if np.isnan(z.mult) else z.mult, actual=None if np.isnan(z.y) else z.y, st=int(z.st)) for z in rows.itertuples()])
# baseline function check
T = L.sample(150, random_state=1)
bad = 0; mxd = 0.0
for z in T.itertuples():
    r = q(f"select p_over, p_under from nba_research.x2_bv2_price('{z.d.date()}', 'D', {int(z.pid)}, '{L.at[z.Index, 'prop']}', {z.line})")
    if len(r) and r.p_over.iloc[0] is not None:
        po, pu = r.p_over.iloc[0], r.p_under.iloc[0]; ref = (po if z.side == "O" else pu) / (po + pu)
        mxd = max(mxd, abs(ref - z.p_base)); bad += abs(ref - z.p_base) > 1e-3
emit("fn_check", n=len(T), mismatches=int(bad), max_abs_diff=mxd)

conn.execute("create table if not exists nba_research.x2_udblend7_out (section text, j jsonb)")
conn.execute("delete from nba_research.x2_udblend7_out")
with conn.cursor() as cur, cur.copy("copy nba_research.x2_udblend7_out (section,j) from stdin") as cp:
    for s, j in OUT: cp.write_row((s, j))
log("done", len(OUT))
